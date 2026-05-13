"""Twilio WhatsApp Webhook 入口。

职责（必须在 15s 内返回）：
1. 验签（RequestValidator）
2. 查用户档案 + 限额
3. 图片：入 arq 队列 + TwiML ACK
4. 文本：Onboarding / 设置过敏原 / 语言 / 货币 / 帮助
"""
import logging
import re
from contextlib import asynccontextmanager

import redis.asyncio as aioredis
from arq import create_pool
from arq.connections import RedisSettings
from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import Response
from twilio.request_validator import RequestValidator
from twilio.twiml.messaging_response import MessagingResponse

from config import settings
from database import (
    check_and_reserve_usage,
    delete_user_profile,
    get_remaining_quota,
    get_user_profile,
    init_db,
    update_user_profile,
)
from exchange_rate import refresh_exchange_rates
from i18n import is_supported_language, t
from knowledge_base import load_knowledge_base
from language_detection import detect_initial_language
from logging_conf import setup_logging
from session_state import clear_menu_context, get_menu_context

logger = logging.getLogger(__name__)

_ALLERGY_PREFIX = "allergy:"
_LANG_PREFIX = "lang:"
_CURRENCY_PREFIX = "currency:"
_ORDER_PREFIX = "order"
_DELETE_PREFIX = "delete:"
_HELP_TRIGGERS = {"help", "?", "/help", "帮助", "菜单", "命令"}
_MAX_ALLERGY_LEN = 200
_ALLERGEN_SANITIZE_RE = re.compile(r"[^\w\s,\u4e00-\u9fff\-\+]", re.UNICODE)
_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
_ORDER_ARGS_RE = re.compile(r"^\s*order\s+([\d,\s]+)\s*$", re.IGNORECASE)


# 目的地语言自动推断：UI 语言即同时为目的地语（用户在当地旅行）
# 否则默认印尼语（主打市场）
def _infer_destination_lang(ui_lang: str) -> str:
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


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging(settings.log_level)
    init_db()
    try:
        count = load_knowledge_base()
        logger.info("knowledge base seeded: %d dishes", count)
    except Exception:
        logger.exception("knowledge base seed failed; continuing without it")

    redis_pool = await create_pool(RedisSettings.from_dsn(settings.redis_url))
    app.state.redis = redis_pool

    # 启动时预热汇率缓存（用原始 redis 连接，arq pool 不直接暴露 get/set）
    app.state.rate_redis = aioredis.from_url(settings.redis_url, decode_responses=True)
    await refresh_exchange_rates(app.state.rate_redis)

    logger.info("app startup: redis=%s model=%s limit=%d",
                settings.redis_url, settings.gemini_model, settings.daily_limit)
    try:
        yield
    finally:
        await app.state.rate_redis.close()
        await redis_pool.close()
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
    From: str = Form(...),
    Body: str | None = Form(None),
    NumMedia: int = Form(0),
    MediaUrl0: str | None = Form(None),
    _: None = Depends(verify_twilio_signature),
) -> Response:
    whatsapp_id = From
    profile = get_user_profile(whatsapp_id)
    user_allergens = (profile or {}).get("allergen_list") or "None specified"
    if profile is None:
        # 首次交互：脚本嗅探 + 国家码启发式
        lang = detect_initial_language(
            whatsapp_id, Body, set(settings.supported_languages)
        )
        if lang != "en":
            update_user_profile(whatsapp_id, ui_language=lang)
            logger.info("language auto-detected user=%s lang=%s", whatsapp_id, lang)
    else:
        lang = _user_lang(profile)

    # --- 情况 1：图片 ---
    if NumMedia > 0 and MediaUrl0:
        ok, remaining = check_and_reserve_usage(whatsapp_id, settings.daily_limit)
        if not ok:
            logger.info("daily limit hit user=%s", whatsapp_id)
            return _twiml(t("limit_reached", lang, limit=settings.daily_limit))

        redis = request.app.state.redis
        user_currency = (profile or {}).get("home_currency") or "USD"
        await redis.enqueue_job(
            "analyze_menu", whatsapp_id, MediaUrl0, user_allergens, lang, user_currency,
        )
        logger.info("enqueued user=%s remaining=%d", whatsapp_id, remaining)
        return _twiml(t("analyzing", lang, remaining=remaining))

    # --- 情况 2：文本 ---
    if Body:
        text_raw = Body.strip()
        text_lower = text_raw.lower()

        # 2_help. 帮助命令（精准匹配，优先级最高，避免与其他指令冲突）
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
            payload = text_raw[len(_ALLERGY_PREFIX):].strip()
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
            code = text_raw[len(_LANG_PREFIX):].strip().lower()
            if not is_supported_language(code):
                supported = ", ".join(settings.supported_languages)
                return _twiml(t("lang_invalid", lang, value=code, supported=supported))
            update_user_profile(whatsapp_id, ui_language=code)
            logger.info("language updated user=%s lang=%s", whatsapp_id, code)
            return _twiml(t("lang_set_ok", code))

        # 2c. 设置货币
        if text_lower.startswith(_CURRENCY_PREFIX):
            code = text_raw[len(_CURRENCY_PREFIX):].strip().upper()
            if not _CURRENCY_RE.match(code):
                return _twiml(t("currency_invalid", lang, value=code))
            update_user_profile(whatsapp_id, home_currency=code)
            logger.info("currency updated user=%s currency=%s", whatsapp_id, code)
            return _twiml(t("currency_set_ok", lang, currency=code))

        # 2c2. 删除个人数据（GDPR/PDP 合规）
        if text_lower.startswith(_DELETE_PREFIX):
            arg = text_raw[len(_DELETE_PREFIX):].strip().lower()
            if arg == "all":
                await clear_menu_context(request.app.state.rate_redis, whatsapp_id)
                delete_user_profile(whatsapp_id)
                logger.info("user data deleted user=%s", whatsapp_id)
                return _twiml(t("data_deleted", lang))
            return _twiml(t("delete_invalid", lang))

        # 2c3. 点餐话术：'order 1,3' 或单个数字 '1'
        if text_lower.startswith(_ORDER_PREFIX) or text_lower.isdigit():
            menu_names = await get_menu_context(request.app.state.rate_redis, whatsapp_id)
            if not menu_names:
                return _twiml(t("no_recent_menu", lang))

            if text_lower.isdigit():
                order_text = f"order {text_lower}"
            else:
                order_text = text_lower

            indices = _parse_order_indices(order_text, max_index=len(menu_names))
            if not indices:
                return _twiml(t("order_invalid", lang, max_index=len(menu_names)))

            selected = [menu_names[i] for i in indices]
            dest_lang = _infer_destination_lang(lang)
            await request.app.state.redis.enqueue_job(
                "generate_phrase", whatsapp_id, selected, user_allergens, dest_lang, lang,
            )
            logger.info("phrase gen enqueued user=%s dishes=%d", whatsapp_id, len(selected))
            return _twiml(t("generating_phrase", lang, count=len(selected)))

        # 2d. Onboarding / 帮助
        update_user_profile(whatsapp_id)
        is_new = profile is None
        greeting = t("welcome_new", lang) if is_new else t("welcome_back", lang)
        return _twiml(
            greeting
            + t("guide", lang, allergens=user_allergens, limit=settings.daily_limit)
            + t("help_hint", lang)
        )

    return Response(status_code=204)


@app.get("/healthz")
async def healthz() -> dict:
    return {"status": "ok", "model": settings.gemini_model}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
