"""Twilio WhatsApp Webhook 入口。

职责（必须在 15s 内返回）：
1. 验签（RequestValidator）
2. 查用户档案 + 限额
3. 图片：入 arq 队列 + TwiML ACK
4. 文本：Onboarding / 设置过敏原 / 帮助
"""
import logging
import re
from contextlib import asynccontextmanager

from arq import create_pool
from arq.connections import RedisSettings
from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import Response
from twilio.request_validator import RequestValidator
from twilio.twiml.messaging_response import MessagingResponse

from ai_engine import analyze_menu_with_allergens  # 用于本地无 worker 模式（测试）
from config import settings
from database import check_and_reserve_usage, get_user_profile, init_db, update_user_profile
from logging_conf import setup_logging

logger = logging.getLogger(__name__)

_ALLERGY_PREFIX = "allergy:"
_MAX_ALLERGY_LEN = 200
_ALLERGEN_SANITIZE_RE = re.compile(r"[^\w\s,\u4e00-\u9fff\-\+]", re.UNICODE)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging(settings.log_level)
    init_db()
    app.state.redis = await create_pool(RedisSettings.from_dsn(settings.redis_url))
    logger.info("app startup: redis=%s model=%s limit=%d",
                settings.redis_url, settings.gemini_model, settings.daily_limit)
    try:
        yield
    finally:
        await app.state.redis.close()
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


async def verify_twilio_signature(request: Request) -> None:
    """校验 Twilio Webhook 签名。失败抛 403。"""
    if not settings.validate_twilio_signature:
        return

    signature = request.headers.get("X-Twilio-Signature", "")
    if not signature:
        logger.warning("missing X-Twilio-Signature header")
        raise HTTPException(status_code=403, detail="missing signature")

    # 构造被签名的 URL：优先 PUBLIC_BASE_URL（ngrok 场景），否则从请求推断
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

    # --- 情况 1：图片 ---
    if NumMedia > 0 and MediaUrl0:
        ok, remaining = check_and_reserve_usage(whatsapp_id, settings.daily_limit)
        if not ok:
            logger.info("daily limit hit user=%s", whatsapp_id)
            return _twiml(
                f"⚠️ *今日额度已用完*\n"
                f"每人每日限 {settings.daily_limit} 次解析，明天再试吧～"
            )

        redis = request.app.state.redis
        await redis.enqueue_job("analyze_menu", whatsapp_id, MediaUrl0, user_allergens)
        logger.info("enqueued user=%s remaining=%d", whatsapp_id, remaining)
        return _twiml(
            "🍽️ *AI 营养师正在解析菜单并筛查过敏原*\n"
            f"_约需 10-15 秒，今日剩余 {remaining} 次_"
        )

    # --- 情况 2：文本 ---
    if Body:
        text_raw = Body.strip()

        if text_raw.lower().startswith(_ALLERGY_PREFIX):
            payload = text_raw[len(_ALLERGY_PREFIX):].strip()
            if len(payload) > _MAX_ALLERGY_LEN:
                return _twiml(
                    f"⚠️ 过敏原列表过长（>{_MAX_ALLERGY_LEN} 字符），请精简后重试。"
                )
            allergens = _normalize_allergens(payload)
            if not allergens:
                return _twiml("⚠️ 未识别到有效过敏原。示例：\n`allergy: peanuts, shrimp`")
            update_user_profile(whatsapp_id, allergen_list=allergens, state="idle")
            logger.info("allergen updated user=%s value=%s", whatsapp_id, allergens)
            return _twiml(
                f"✅ *设置成功!*\n"
                f"已记住您的过敏原: *{allergens}*\n"
                f"_现在可以发送菜单照片了_"
            )

        # Onboarding：首次交互或任意文本 → 欢迎 + 状态
        update_user_profile(whatsapp_id)  # 刷新 last_interaction
        is_new = profile is None
        greeting = "👋 *欢迎使用 AI 旅行点餐助手*" if is_new else "👋 *您好*"
        return _twiml(
            f"{greeting}\n\n"
            f"- 发送 `allergy: 花生, 虾` 来记录过敏原\n"
            f"- 发送 *菜单照片* 我会翻译 + 筛查风险\n\n"
            f"_当前过敏原配置: {user_allergens}_\n"
            f"_每日额度: {settings.daily_limit} 次_"
        )

    return Response(status_code=204)


@app.get("/healthz")
async def healthz() -> dict:
    return {"status": "ok", "model": settings.gemini_model}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
