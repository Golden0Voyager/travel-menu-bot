"""Twilio Webhook 签名校验依赖。"""

import logging

from fastapi import HTTPException, Request
from twilio.request_validator import RequestValidator

from config import settings

logger = logging.getLogger(__name__)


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
