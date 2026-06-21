"""Twilio WhatsApp Webhook 路由。

职责（必须在 15s 内返回）：
1. 验签（RequestValidator）
2. 查用户档案 + 限额
3. 图片：BackgroundTasks 异步处理 + TwiML ACK
4. 文本：Onboarding / 设置过敏原 / 语言 / 货币 / 帮助 / 点餐话术
"""

import logging

from fastapi import APIRouter, BackgroundTasks, Depends, Form, Request, Response
from twilio.rest import Client as TwilioClient
from twilio.twiml.messaging_response import MessagingResponse

import menu_service
from auth.twilio_auth import verify_twilio_signature
from config import settings
from database import (
    check_and_reserve_usage_async,
    create_favorite,
    create_order,
    delete_user_data_cascade,
    delete_user_profile,
    get_favorites_by_user,
    get_menu_dishes_by_session,
    get_menu_sessions_by_user,
    get_orders_by_user,
    get_remaining_quota,
    get_user_profile,
    get_user_profile_async,
    update_user_profile,
    update_user_profile_async,
)
from i18n import is_supported_language, t
from language_detection import country_from_phone, detect_initial_language
from services.whatsapp_service import (
    _ALLERGY_PREFIX,
    _ATE_RE,
    _COMMA_NORMALIZE,
    _CURRENCY_PREFIX,
    _CURRENCY_RE,
    _DELETE_PREFIX,
    _DISLIKE_PREFIX,
    _FAVORITES_TRIGGERS,
    _GREETING_TRIGGERS,
    _HELP_TRIGGERS,
    _LANG_PREFIX,
    _LIKE_PREFIX,
    _LOCATION_PREFIX,
    _MAX_ALLERGY_LEN,
    _MAX_LOCATION_LEN,
    _MAX_QUESTION_LEN,
    _ORDER_PREFIX,
    _PUNCT_NORMALIZE,
    _RECORDS_TRIGGERS,
    _SAVE_RE,
    _TELL_ARGS_RE,
    _TELL_PREFIX,
    _TIPS_TRIGGERS,
    _WHERE_PREFIX,
    _clear_menu_context,
    _get_menu_context,
    _infer_destination_lang,
    _normalize_allergens,
    _parse_order_indices,
    _save_menu_context,
    _user_lang,
)

logger = logging.getLogger(__name__)
router = APIRouter()

# 合法的 Twilio 媒体域名（防 SSRF）
_TWILIO_MEDIA_DOMAINS = {"api.twilio.com", "media.twiliocdn.com"}


def _is_twilio_media_url(url: str) -> bool:
    """校验 URL 是否来自 Twilio 官方媒体域名。"""
    try:
        from urllib.parse import urlparse

        parsed = urlparse(url)
        if parsed.scheme != "https":
            return False
        return parsed.netloc.lower() in _TWILIO_MEDIA_DOMAINS
    except Exception:
        return False


def _twiml(body: str) -> Response:
    resp = MessagingResponse()
    resp.message(body)
    return Response(content=str(resp), media_type="application/xml")


async def _safe_background_run(notify_twilio: TwilioClient, notify_user: str, coro, *args, **kwargs) -> None:
    """包装 BackgroundTask：失败时给用户发友好提示。FastAPI 会吞掉 BackgroundTasks 的异常，必须自己兜底。"""
    try:
        await coro(*args, **kwargs)
    except Exception:
        logger.exception("background task failed user=%s", notify_user)
        await menu_service.notify_failure(notify_twilio, notify_user)


@router.post("/webhook")
async def whatsapp_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    from_: str = Form(..., alias="From"),
    body_text: str | None = Form(None, alias="Body"),
    num_media: int = Form(0, alias="NumMedia"),
    media_url0: str | None = Form(None, alias="MediaUrl0"),
    _: None = Depends(verify_twilio_signature),
) -> Response:
    whatsapp_id = from_
    profile = await get_user_profile_async(whatsapp_id)
    is_new_user = profile is None
    user_allergens = (profile or {}).get("allergen_list") or "None specified"
    if is_new_user:
        # 首次交互：脚本嗅探 + 国家码启发式
        lang = detect_initial_language(whatsapp_id, body_text, set(settings.supported_languages))
        if lang != "en":
            await update_user_profile_async(whatsapp_id, ui_language=lang)
            logger.info("language auto-detected user=%s lang=%s", whatsapp_id, lang)
    else:
        lang = _user_lang(profile)

    app = request.app

    # --- 情况 1：图片 ---
    if num_media > 0 and media_url0:
        if not _is_twilio_media_url(media_url0):
            logger.warning("invalid media_url rejected user=%s url=%s", whatsapp_id, media_url0)
            return _twiml(t("photo_error", lang))

        ok, remaining = await check_and_reserve_usage_async(whatsapp_id, settings.daily_limit)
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
            await update_user_profile_async(whatsapp_id)

        background_tasks.add_task(
            _safe_background_run,
            app.state.twilio,
            whatsapp_id,
            menu_service.analyze_and_reply,
            http=app.state.http,
            twilio=app.state.twilio,
            whatsapp_id=whatsapp_id,
            media_url=media_url0,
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
            whatsapp_id,
            remaining,
            is_new_user,
            destination_country,
            phone_country_hint,
        )
        return _twiml(t("analyzing", lang, remaining=remaining))

    # --- 情况 2：文本 ---
    if body_text:
        text_raw = body_text.strip()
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
            payload = text_cmd[len(_ALLERGY_PREFIX) :].strip()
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
            code = text_cmd[len(_LANG_PREFIX) :].strip().lower()
            if not is_supported_language(code):
                supported = ", ".join(settings.supported_languages)
                return _twiml(t("lang_invalid", lang, value=code, supported=supported))
            update_user_profile(whatsapp_id, ui_language=code)
            logger.info("language updated user=%s lang=%s", whatsapp_id, code)
            return _twiml(t("lang_set_ok", code))

        # 2c. 设置货币
        if text_lower.startswith(_CURRENCY_PREFIX):
            code = text_cmd[len(_CURRENCY_PREFIX) :].strip().upper()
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
            payload = text_cmd[len(_DISLIKE_PREFIX) :].strip()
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
            payload = text_cmd[len(_LIKE_PREFIX) :].strip()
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
            arg = text_cmd[len(_DELETE_PREFIX) :].strip().lower()
            if arg == "all":
                _clear_menu_context(app, whatsapp_id)
                profile = get_user_profile(whatsapp_id)
                if profile:
                    delete_user_data_cascade(profile["id"])
                else:
                    delete_user_profile(whatsapp_id)
                logger.info("user data deleted user=%s", whatsapp_id)
                return _twiml(t("data_deleted", lang))
            return _twiml(t("delete_invalid", lang))

        # 2c3. 收藏菜品：save 1 或 收藏 1
        m_save = _SAVE_RE.match(text_raw)
        if m_save:
            seq = int(m_save.group(1))
            profile = get_user_profile(whatsapp_id)
            if not profile:
                return _twiml(t("no_recent_menu", lang))
            user_id = profile["id"]
            sessions = get_menu_sessions_by_user(user_id, limit=1)
            if not sessions:
                return _twiml(t("no_recent_menu", lang))
            dishes = get_menu_dishes_by_session(sessions[0]["id"])
            dish = next((d for d in dishes if d["seq"] == seq), None)
            if not dish:
                return _twiml(t("save_invalid", lang, max_index=len(dishes)))
            create_favorite(user_id, dish["id"])
            return _twiml(t("save_ok", lang, dish=dish.get("translated_name") or dish["original_name"]))

        # 2c4. 查看收藏
        if text_lower in _FAVORITES_TRIGGERS:
            profile = get_user_profile(whatsapp_id)
            if not profile:
                return _twiml(t("favorites_empty", lang))
            favs = get_favorites_by_user(profile["id"])
            if not favs:
                return _twiml(t("favorites_empty", lang))
            lines = [t("favorites_header", lang, count=len(favs))]
            for i, f in enumerate(favs, 1):
                name = f.get("translated_name") or f["original_name"]
                lines.append(f"{i}. {name}")
            return _twiml("\n".join(lines))

        # 2c5. 记录消费：ate <dish_name> 或 吃了 <dish_name> 或 记录 <dish_name>
        m_ate = _ATE_RE.match(text_raw)
        if m_ate:
            dish_name = m_ate.group(1).strip()
            profile = get_user_profile(whatsapp_id)
            if not profile:
                return _twiml(t("profile_missing", lang))
            create_order(profile["id"], dish_name=dish_name)
            return _twiml(t("ate_ok", lang, dish=dish_name))

        # 2c6. 查看消费记录
        if text_lower in _RECORDS_TRIGGERS:
            profile = get_user_profile(whatsapp_id)
            if not profile:
                return _twiml(t("records_empty", lang))
            orders = get_orders_by_user(profile["id"], limit=20)
            if not orders:
                return _twiml(t("records_empty", lang))
            lines = [t("records_header", lang, count=len(orders))]
            for i, o in enumerate(orders, 1):
                price = o.get("price_original") or ""
                rest = o.get("restaurant_name") or ""
                line = f"{i}. {o['dish_name']}"
                if rest:
                    line += f" @ {rest}"
                if price:
                    line += f" — {price}"
                lines.append(line)
            return _twiml("\n".join(lines))

        # 2c7. 点餐话术：'order 1,3' 或单个数字 '1'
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
                return _twiml(t("tell_no_menu_or_invalid", lang, max_index=len(menu_dicts)))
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
                whatsapp_id,
                idx + 1,
                dish["original_name"],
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
