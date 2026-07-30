"""Twilio WhatsApp Webhook 入口。

职责（必须在 15s 内返回）：
1. 验签（RequestValidator）
2. 查用户档案 + 限额
3. 图片：BackgroundTasks 异步处理 + TwiML ACK
4. 文本：Onboarding / 设置过敏原 / 语言 / 货币 / 帮助 / 点餐话术

本分支用 FastAPI BackgroundTasks 替代 arq + Redis 队列，
单进程跑得动，适合 Render Free 等单容器免费层。
菜单上下文和汇率缓存改用进程内内存，不再依赖 Redis。
"""
import logging
import re
import time
from contextlib import asynccontextmanager

import aiohttp
from fastapi import BackgroundTasks, Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import Response
from twilio.request_validator import RequestValidator
from twilio.rest import Client as TwilioClient
from twilio.twiml.messaging_response import MessagingResponse

import menu_service
from config import settings
from database import (
    check_and_reserve_usage,
    delete_user_profile,
    get_remaining_quota,
    get_user_profile,
    init_db,
    update_user_profile,
)
from exchange_rate import fetch_rates_from_api
from i18n import is_supported_language, t
from knowledge_base import build_grounding_context, load_all_dishes, load_knowledge_base
from language_detection import country_from_phone, detect_initial_language
from logging_conf import setup_logging

logger = logging.getLogger(__name__)

_ALLERGY_PREFIX = "allergy:"
_LANG_PREFIX = "lang:"
_CURRENCY_PREFIX = "currency:"
_LOCATION_PREFIX = "location:"
_WHERE_PREFIX = "where:"
_DISLIKE_PREFIX = "dislike:"
_LIKE_PREFIX = "like:"
_ORDER_PREFIX = "order"
_TELL_PREFIX = "tell"
_DELETE_PREFIX = "delete:"
_HELP_TRIGGERS = {"help", "?", "/help", "帮助", "菜单", "命令"}
_TIPS_TRIGGERS = {"tips", "tip", "拍照", "拍照技巧"}
_GREETING_TRIGGERS = {"hi", "hello", "hey", "你好", "嗨", "您好", "哈喽"}
_MAX_ALLERGY_LEN = 200
_MAX_LOCATION_LEN = 64
_MAX_QUESTION_LEN = 200
_ALLERGEN_SANITIZE_RE = re.compile(r"[^\w\s,一-鿿\-\+]", re.UNICODE)
_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
_ORDER_ARGS_RE = re.compile(r"^\s*order\s+([\d,\s]+)\s*$", re.IGNORECASE)
_TELL_ARGS_RE = re.compile(r"^\s*tell\s+(\d+)\s*$", re.IGNORECASE)
# 命令分隔符归一化：把第一个 [空白]*[: ：=][空白]* 规整成 ':'。
# 容错对象：中文全角冒号、等号、冒号前后多余空格。仅替换首个分隔符，
# 保证 payload 内的合法冒号（如 'where: Tokyo:Shinjuku'）不被破坏。
_PUNCT_NORMALIZE = re.compile(r"\s*[:：=]\s*")
# 逗号归一化：中文全角逗号 `，` 和 Chinese enum 顿号 `、` → ASCII `,`。
# 全局替换（不限制 count）：'order 1，2，3' 一次性全部正常化。
# 影响范围：order 命令的索引列表；allergy/like/dislike 的多值 payload。
_COMMA_NORMALIZE = re.compile(r"[，、]")
_MENU_CONTEXT_TTL = 1800  # 30 分钟


def _infer_destination_lang(ui_lang: str) -> str:
    """UI 语言即同时为目的地语；非东南亚则默认印尼语。"""
    if ui_lang in {"id", "ms", "th", "vi", "tl"}:
        return ui_lang
    return "id"


def _parse_order_indices(text: str, max_index: int) -> list[int]:
    """'order 1,3' → [0, 2]。无效返回空列表。"""
    m = _ORDER_ARGS_RE.match(text)
    if not m:
        return []
    try:
        indices = [int(x.strip()) - 1 for x in m.group(1).split(",") if x.strip()]
    except ValueError:
        return []
    return [i for i in indices if 0 <= i < max_index]


# --- 内存版菜单上下文（替代 Redis 的 session_state） ---

def _save_menu_context(app: FastAPI, whatsapp_id: str, dishes: list[dict]) -> None:
    app.state.menu_context[whatsapp_id] = (time.time(), dishes)


def _get_menu_context(app: FastAPI, whatsapp_id: str) -> list[dict]:
    entry = app.state.menu_context.get(whatsapp_id)
    if not entry:
        return []
    ts, dishes = entry
    if time.time() - ts > _MENU_CONTEXT_TTL:
        app.state.menu_context.pop(whatsapp_id, None)
        return []
    return dishes


def _clear_menu_context(app: FastAPI, whatsapp_id: str) -> None:
    app.state.menu_context.pop(whatsapp_id, None)


async def _safe_background_run(notify_twilio: TwilioClient, notify_user: str, coro, *args, **kwargs) -> None:
    """包装 BackgroundTask：失败时给用户发友好提示。FastAPI 会吞掉 BackgroundTasks 的异常，必须自己兜底。

    notify_twilio / notify_user 的名字刻意避开 menu_service 函数签名里的 twilio / whatsapp_id，
    防止 kwargs 冲突。
    """
    try:
        await coro(*args, **kwargs)
    except Exception:
        logger.exception("background task failed user=%s", notify_user)
        await menu_service.notify_failure(notify_twilio, notify_user)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging(settings.log_level)
    init_db()
    try:
        count = load_knowledge_base()
        logger.info("knowledge base seeded: %d dishes", count)
    except Exception:
        logger.exception("knowledge base seed failed; continuing without it")

    # 共享的 aiohttp 会话 + Twilio 客户端
    app.state.http = aiohttp.ClientSession(trust_env=True)
    app.state.twilio = TwilioClient(settings.twilio_account_sid, settings.twilio_auth_token)

    # 内存缓存替代 Redis
    app.state.menu_context = {}  # whatsapp_id -> (timestamp, list[dict])
    app.state.exchange_rates = await fetch_rates_from_api()
    if app.state.exchange_rates:
        logger.info("exchange rates loaded: %d currencies", len(app.state.exchange_rates))

    # 菜库 grounding context（一次加载，常驻内存）
    try:
        dishes = load_all_dishes()
        app.state.grounding = build_grounding_context(dishes) if dishes else None
    except Exception:
        logger.exception("grounding context load failed")
        app.state.grounding = None

    logger.info(
        "app startup: model_chain=%s limit=%d",
        ",".join(settings.gemini_models),
        settings.daily_limit,
    )
    try:
        yield
    finally:
        await app.state.http.close()
        logger.info("app shutdown")


app = FastAPI(lifespan=lifespan)


# --- 工具函数 ---

def _twiml(body: str) -> Response:
    resp = MessagingResponse()
    resp.message(body)
    return Response(content=str(resp), media_type="application/xml")


def _normalize_allergens(raw: str) -> str:
    cleaned = _ALLERGEN_SANITIZE_RE.sub("", raw).strip().lower()
    return ", ".join(p.strip() for p in cleaned.split(",") if p.strip())


def _user_lang(profile: dict | None) -> str:
    return (profile or {}).get("ui_language") or "en"


async def verify_twilio_signature(request: Request) -> None:
    """校验 Twilio Webhook 签名。失败抛 403。"""
    if not settings.validate_twilio_signature:
        return

    signature = request.headers.get("X-Twilio-Signature", "")
    if not signature:
        logger.warning("missing X-Twilio-Signature header")
        raise HTTPException(status_code=403, detail="missing signature")

    if settings.public_base_url:
        url = settings.public_base_url.rstrip("/") + request.url.path
        if request.url.query:
            url += "?" + request.url.query
    else:
        url = str(request.url)

    form = await request.form()
    params = {k: v for k, v in form.items() if isinstance(v, str)}

    validator = RequestValidator(settings.twilio_auth_token)
    if not validator.validate(url, params, signature):
        logger.warning("invalid twilio signature url=%s", url)
        raise HTTPException(status_code=403, detail="invalid signature")


# --- 主路由 ---

@app.post("/webhook")
async def whatsapp_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    From: str = Form(...),
    Body: str | None = Form(None),
    NumMedia: int = Form(0),
    MediaUrl0: str | None = Form(None),
    _: None = Depends(verify_twilio_signature),
) -> Response:
    whatsapp_id = From
    profile = get_user_profile(whatsapp_id)
    is_new_user = profile is None
    user_allergens = (profile or {}).get("allergen_list") or "None specified"
    if is_new_user:
        # 首次交互：脚本嗅探 + 国家码启发式
        lang = detect_initial_language(
            whatsapp_id, Body, set(settings.supported_languages)
        )
        if lang != "en":
            update_user_profile(whatsapp_id, ui_language=lang)
            logger.info("language auto-detected user=%s lang=%s", whatsapp_id, lang)
    else:
        lang = _user_lang(profile)

    app = request.app

    # --- 情况 1：图片 ---
    if NumMedia > 0 and MediaUrl0:
        ok, remaining = check_and_reserve_usage(whatsapp_id, settings.daily_limit)
        if not ok:
            logger.info("daily limit hit user=%s", whatsapp_id)
            return _twiml(t("limit_reached", lang, limit=settings.daily_limit))

        user_currency = (profile or {}).get("home_currency") or "USD"
        exchange_rate = None
        if user_currency != "IDR" and app.state.exchange_rates:
            exchange_rate = app.state.exchange_rates.get(user_currency)

        # Location 三层信号：用户显式设置 + 手机号兜底（账单 OCR 由 Gemini 自己看图）
        destination_country = (profile or {}).get("destination_country") or None
        phone_country_hint = country_from_phone(whatsapp_id)
        # 偏好软约束：影响 TOP 推荐排序，不剔除菜
        disliked_ingredients = (profile or {}).get("disliked_ingredients") or None
        liked_flavors = (profile or {}).get("liked_flavors") or None

        async def _save_dishes(wid: str, dishes: list[dict]) -> None:
            _save_menu_context(app, wid, dishes)

        # 同步落 profile 防止短时间内连发多张图片重复触发新用户判定
        if is_new_user:
            update_user_profile(whatsapp_id)

        background_tasks.add_task(
            _safe_background_run,
            app.state.twilio,
            whatsapp_id,
            menu_service.analyze_and_reply,
            http=app.state.http,
            twilio=app.state.twilio,
            whatsapp_id=whatsapp_id,
            media_url=MediaUrl0,
            allergens=user_allergens,
            target_lang=lang,
            home_currency=user_currency,
            exchange_rate=exchange_rate,
            grounding=app.state.grounding,
            destination_country=destination_country,
            phone_country_hint=phone_country_hint,
            disliked_ingredients=disliked_ingredients,
            liked_flavors=liked_flavors,
            on_dishes_extracted=_save_dishes,
        )

        # 新用户首次发图：分析完成后再发拍照 tips（让用户先看到价值，再被教育）
        if is_new_user:
            async def _post_analysis_tips(twilio_client, wid: str, ui_lang: str) -> None:
                try:
                    body = t("photo_tips_full", ui_lang)
                    await menu_service.send_whatsapp(twilio_client, wid, body)
                except Exception:
                    logger.exception("post-analysis tips send failed user=%s", wid)

            background_tasks.add_task(
                _post_analysis_tips,
                app.state.twilio,
                whatsapp_id,
                lang,
            )

        logger.info(
            "analyze scheduled user=%s remaining=%d new=%s dest=%s phone_hint=%s",
            whatsapp_id, remaining, is_new_user, destination_country, phone_country_hint,
        )
        return _twiml(t("analyzing", lang, remaining=remaining))

    # --- 情况 2：文本 ---
    if Body:
        text_raw = Body.strip()
        # text_cmd：归一化首个分隔符（全角冒号 / 等号 / 多余空格）+ 所有逗号（全角 / 顿号）。
        # 用于命令前缀匹配 + payload 截取；保留大小写以便 Allergy: Peanut 仍能正确提取。
        text_cmd = _PUNCT_NORMALIZE.sub(":", text_raw, count=1)
        text_cmd = _COMMA_NORMALIZE.sub(",", text_cmd)
        text_lower = text_cmd.lower()

        # 2_help. 帮助命令（精准匹配，优先级最高）
        if text_lower in _HELP_TRIGGERS:
            user_currency = (profile or {}).get("home_currency") or "USD"
            remaining = get_remaining_quota(whatsapp_id, settings.daily_limit)
            return _twiml(
                t(
                    "help",
                    lang,
                    allergens=user_allergens,
                    lang_code=lang,
                    currency=user_currency,
                    remaining=remaining,
                    limit=settings.daily_limit,
                    supported=", ".join(settings.supported_languages),
                )
            )

        # 2a. 设置过敏原
        if text_lower.startswith(_ALLERGY_PREFIX):
            payload = text_cmd[len(_ALLERGY_PREFIX):].strip()
            if len(payload) > _MAX_ALLERGY_LEN:
                return _twiml(t("allergy_too_long", lang, max_len=_MAX_ALLERGY_LEN))
            allergens = _normalize_allergens(payload)
            if not allergens:
                return _twiml(t("allergy_empty", lang))
            update_user_profile(whatsapp_id, allergen_list=allergens, state="idle")
            logger.info("allergen updated user=%s value=%s", whatsapp_id, allergens)
            return _twiml(t("allergy_set_ok", lang, allergens=allergens))

        # 2b. 设置语言
        if text_lower.startswith(_LANG_PREFIX):
            code = text_cmd[len(_LANG_PREFIX):].strip().lower()
            if not is_supported_language(code):
                supported = ", ".join(settings.supported_languages)
                return _twiml(t("lang_invalid", lang, value=code, supported=supported))
            update_user_profile(whatsapp_id, ui_language=code)
            logger.info("language updated user=%s lang=%s", whatsapp_id, code)
            return _twiml(t("lang_set_ok", code))

        # 2c. 设置货币
        if text_lower.startswith(_CURRENCY_PREFIX):
            code = text_cmd[len(_CURRENCY_PREFIX):].strip().upper()
            if not _CURRENCY_RE.match(code):
                return _twiml(t("currency_invalid", lang, value=code))
            update_user_profile(whatsapp_id, home_currency=code)
            logger.info("currency updated user=%s currency=%s", whatsapp_id, code)
            return _twiml(t("currency_set_ok", lang, currency=code))

        # 2c1. 设置目的地（location: / where: 同义）— 影响小费建议 + 地域风味
        if text_lower.startswith(_LOCATION_PREFIX) or text_lower.startswith(_WHERE_PREFIX):
            prefix_len = len(_LOCATION_PREFIX) if text_lower.startswith(_LOCATION_PREFIX) else len(_WHERE_PREFIX)
            payload = text_cmd[prefix_len:].strip()
            if payload.lower() in {"clear", "remove", "none", "off", "清除", "删除"}:
                update_user_profile(whatsapp_id, destination_country=None)
                logger.info("destination cleared user=%s", whatsapp_id)
                return _twiml(t("location_cleared", lang))
            if not payload:
                return _twiml(t("location_too_long", lang, max_len=_MAX_LOCATION_LEN))
            if len(payload) > _MAX_LOCATION_LEN:
                return _twiml(t("location_too_long", lang, max_len=_MAX_LOCATION_LEN))
            update_user_profile(whatsapp_id, destination_country=payload)
            logger.info("destination set user=%s value=%s", whatsapp_id, payload)
            return _twiml(t("location_set_ok", lang, country=payload))

        # 2c2. 设置不喜欢的食材（软约束：含则不进 TOP 推荐，但仍展示）
        if text_lower.startswith(_DISLIKE_PREFIX):
            payload = text_cmd[len(_DISLIKE_PREFIX):].strip()
            if payload.lower() in {"clear", "remove", "none", "off", "清除", "删除"}:
                update_user_profile(whatsapp_id, disliked_ingredients=None)
                logger.info("dislike cleared user=%s", whatsapp_id)
                return _twiml(t("dislike_cleared", lang))
            if len(payload) > _MAX_ALLERGY_LEN:
                return _twiml(t("allergy_too_long", lang, max_len=_MAX_ALLERGY_LEN))
            if not payload:
                return _twiml(t("allergy_empty", lang))
            cleaned = _normalize_allergens(payload)
            if not cleaned:
                return _twiml(t("allergy_empty", lang))
            update_user_profile(whatsapp_id, disliked_ingredients=cleaned)
            logger.info("dislike set user=%s value=%s", whatsapp_id, cleaned)
            return _twiml(t("dislike_set_ok", lang, ingredients=cleaned))

        # 2c3. 设置喜爱口味（软约束：TOP 推荐向其倾斜）
        if text_lower.startswith(_LIKE_PREFIX):
            payload = text_cmd[len(_LIKE_PREFIX):].strip()
            if payload.lower() in {"clear", "remove", "none", "off", "清除", "删除"}:
                update_user_profile(whatsapp_id, liked_flavors=None)
                logger.info("like cleared user=%s", whatsapp_id)
                return _twiml(t("like_cleared", lang))
            if len(payload) > _MAX_ALLERGY_LEN:
                return _twiml(t("allergy_too_long", lang, max_len=_MAX_ALLERGY_LEN))
            if not payload:
                return _twiml(t("allergy_empty", lang))
            cleaned = _normalize_allergens(payload)
            if not cleaned:
                return _twiml(t("allergy_empty", lang))
            update_user_profile(whatsapp_id, liked_flavors=cleaned)
            logger.info("like set user=%s value=%s", whatsapp_id, cleaned)
            return _twiml(t("like_set_ok", lang, flavors=cleaned))

        # 2c2. 删除个人数据
        if text_lower.startswith(_DELETE_PREFIX):
            arg = text_cmd[len(_DELETE_PREFIX):].strip().lower()
            if arg == "all":
                _clear_menu_context(app, whatsapp_id)
                delete_user_profile(whatsapp_id)
                logger.info("user data deleted user=%s", whatsapp_id)
                return _twiml(t("data_deleted", lang))
            return _twiml(t("delete_invalid", lang))

        # 2c3. 点餐话术：'order 1,3' 或单个数字 '1'
        if text_lower.startswith(_ORDER_PREFIX) or text_lower.isdigit():
            menu_dicts = _get_menu_context(app, whatsapp_id)
            if not menu_dicts:
                return _twiml(t("no_recent_menu", lang))

            order_text = f"order {text_lower}" if text_lower.isdigit() else text_lower
            indices = _parse_order_indices(order_text, max_index=len(menu_dicts))
            if not indices:
                return _twiml(t("order_invalid", lang, max_index=len(menu_dicts)))

            selected_original_names = [menu_dicts[i]["original_name"] for i in indices]
            dest_lang = _infer_destination_lang(lang)
            background_tasks.add_task(
                _safe_background_run,
                app.state.twilio,
                whatsapp_id,
                menu_service.generate_phrase_and_reply,
                twilio=app.state.twilio,
                whatsapp_id=whatsapp_id,
                dish_names=selected_original_names,
                allergens=user_allergens,
                destination_lang=dest_lang,
                user_lang=lang,
            )
            logger.info("phrase scheduled user=%s dishes=%d", whatsapp_id, len(selected_original_names))
            return _twiml(t("generating_phrase", lang, count=len(selected_original_names)))

        # 2c4. 菜品背景介绍：'tell N'（不计入每日额度）
        if text_lower.startswith(_TELL_PREFIX):
            m = _TELL_ARGS_RE.match(text_raw)
            if not m:
                return _twiml(t("tell_invalid", lang))
            idx = int(m.group(1)) - 1
            menu_dicts = _get_menu_context(app, whatsapp_id)
            if not menu_dicts or idx < 0 or idx >= len(menu_dicts):
                return _twiml(
                    t("tell_no_menu_or_invalid", lang, max_index=len(menu_dicts))
                )
            dish = menu_dicts[idx]
            background_tasks.add_task(
                _safe_background_run,
                app.state.twilio,
                whatsapp_id,
                menu_service.generate_dish_lore_and_reply,
                twilio=app.state.twilio,
                whatsapp_id=whatsapp_id,
                dish=dish,
                user_allergens=user_allergens,
                user_lang=lang,
            )
            logger.info(
                "tell scheduled user=%s seq=%d dish=%s",
                whatsapp_id, idx + 1, dish["original_name"],
            )
            return _twiml(t("generating_lore", lang, dish=dish["translated_name"]))

        # 2d. tips 命令：按需返回完整拍照指南（不强推给老用户）
        if text_lower in _TIPS_TRIGGERS:
            return _twiml(t("photo_tips_full", lang))

        # 2e. 多轮对话：菜单上下文（30 分钟内）活跃 + 非问候 + 长度合理时，作为问题路由给 menu_qa。
        # 排除问候词避免误伤；不计入每日图片配额（与 tell N 一致）。
        menu_dicts = _get_menu_context(app, whatsapp_id)
        if (
            menu_dicts
            and text_lower not in _GREETING_TRIGGERS
            and text_lower not in _HELP_TRIGGERS
            and not text_raw.isdigit()
            and 0 < len(text_raw) <= _MAX_QUESTION_LEN
        ):
            user_dest = (profile or {}).get("destination_country") or None
            user_likes = (profile or {}).get("liked_flavors") or None
            user_dislikes = (profile or {}).get("disliked_ingredients") or None
            background_tasks.add_task(
                _safe_background_run,
                app.state.twilio,
                whatsapp_id,
                menu_service.generate_menu_qa_and_reply,
                twilio=app.state.twilio,
                whatsapp_id=whatsapp_id,
                question=text_raw,
                dishes=menu_dicts,
                user_lang=lang,
                allergens=user_allergens,
                likes=user_likes,
                dislikes=user_dislikes,
                destination_country=user_dest,
            )
            logger.info("menu_qa scheduled user=%s q_len=%d", whatsapp_id, len(text_raw))
            return _twiml(t("answering_question", lang))

        # 2f. Onboarding / 帮助
        update_user_profile(whatsapp_id)
        if is_new_user:
            greeting = t("welcome_new", lang)
            tips = t("photo_tips_full", lang)
        else:
            greeting = t("welcome_back", lang)
            tips = ""  # 老用户文本交互不再推 tips（要看 tips 就用 'tips' 命令）
        return _twiml(
            greeting
            + t("guide", lang, allergens=user_allergens, limit=settings.daily_limit)
            + tips
            + t("help_hint", lang)
        )

    return Response(status_code=204)


@app.get("/healthz")
async def healthz() -> dict:
    return {
        "status": "ok",
        "model": settings.gemini_models[0],
        "model_chain": list(settings.gemini_models),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
