"""FastAPI 纯净入口：创建 App、注册路由、lifespan。

Twilio WhatsApp 业务逻辑已迁移至 routers/webhook.py 与 services/whatsapp_service.py。
"""
import logging
from contextlib import asynccontextmanager

import aiohttp
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from twilio.rest import Client as TwilioClient

from config import settings
from database import init_db, seed_default_admin
from exchange_rate import fetch_rates_from_api
from knowledge_base import build_grounding_context, load_all_dishes, load_knowledge_base
from logging_conf import setup_logging
from routers.admin import router as admin_router
from routers.mobile import router as mobile_router
from routers.public import router as public_router
from routers.webhook import router as webhook_router
from services.whatsapp_service import (
    _clear_menu_context,
    _get_menu_context,
    _save_menu_context,
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging(settings.log_level)
    init_db()
    try:
        seed_default_admin()
    except Exception:
        logger.exception("admin seed failed; continuing without it")
    try:
        count = load_knowledge_base()
        logger.info("knowledge base seeded: %d dishes", count)
    except Exception:
        logger.exception("knowledge base seed failed; continuing without it")

    app.state.http = aiohttp.ClientSession(trust_env=True)
    app.state.twilio = TwilioClient(settings.twilio_account_sid, settings.twilio_auth_token)

    app.state.menu_context = {}
    app.state.menu_tasks = {}
    app.state.exchange_rates = await fetch_rates_from_api()
    if app.state.exchange_rates:
        logger.info("exchange rates loaded: %d currencies", len(app.state.exchange_rates))

    try:
        dishes = load_all_dishes()
        app.state.grounding = build_grounding_context(dishes) if dishes else None
    except Exception:
        logger.exception("grounding context load failed")
        app.state.grounding = None

    logger.info("app startup: model=%s limit=%d", settings.gemini_model, settings.daily_limit)
    try:
        yield
    finally:
        await app.state.http.close()
        logger.info("app shutdown")


app = FastAPI(lifespan=lifespan, docs_url="/docs", redoc_url="/redoc")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(webhook_router)
app.include_router(mobile_router)
app.include_router(admin_router)
app.include_router(public_router)


@app.get("/healthz")
async def healthz() -> dict:
    return {"status": "ok", "model": settings.gemini_model}


# Re-export 菜单上下文函数以保持 verify_bot.py 的 import 兼容
__all__ = ["app", "lifespan", "_save_menu_context", "_get_menu_context", "_clear_menu_context"]


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
