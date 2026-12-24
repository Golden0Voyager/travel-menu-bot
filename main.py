"""FastAPI 纯净入口：创建 App、注册路由、lifespan。

Twilio WhatsApp 业务逻辑已迁移至 routers/webhook.py 与 services/whatsapp_service.py。
"""

import asyncio
import logging
import pathlib
from contextlib import asynccontextmanager, suppress

import aiohttp
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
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

# TTL 配置
_MENU_CONTEXT_TTL_SECONDS = 30 * 60  # 30 分钟
_MENU_TASK_TTL_SECONDS = 30 * 60  # 30 分钟
_CLEANUP_INTERVAL_SECONDS = 60  # 每分钟清理一次


async def _periodic_cleanup(app: FastAPI) -> None:
    """定期清理过期的 menu_context 和 menu_tasks，防止内存泄漏。"""
    import time

    while True:
        try:
            await asyncio.sleep(_CLEANUP_INTERVAL_SECONDS)
        except asyncio.CancelledError:
            break

        now = time.time()
        # menu_context 格式: {wid: {"dishes": [...], "ts": timestamp}}
        expired_ctx = [
            wid for wid, ctx in app.state.menu_context.items() if now - ctx.get("ts", 0) > _MENU_CONTEXT_TTL_SECONDS
        ]
        for wid in expired_ctx:
            del app.state.menu_context[wid]

        # menu_tasks 格式: {task_id: {"status": ..., "created_at": timestamp, ...}}
        expired_tasks = [
            tid
            for tid, task in app.state.menu_tasks.items()
            if now - task.get("created_at", 0) > _MENU_TASK_TTL_SECONDS
        ]
        for tid in expired_tasks:
            del app.state.menu_tasks[tid]

        if expired_ctx or expired_tasks:
            logger.debug(
                "cleaned up %d expired menu_contexts, %d expired menu_tasks",
                len(expired_ctx),
                len(expired_tasks),
            )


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
    # 启动后台 TTL 清理任务
    cleanup_task = asyncio.create_task(_periodic_cleanup(app))
    app.state._cleanup_task = cleanup_task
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
        if hasattr(app.state, "_cleanup_task"):
            app.state._cleanup_task.cancel()
            with suppress(asyncio.CancelledError):
                await app.state._cleanup_task
        await app.state.http.close()
        logger.info("app shutdown")


app = FastAPI(lifespan=lifespan, docs_url="/docs", redoc_url="/redoc")

# CORS 白名单：生产环境必须显式配置，未配置时只允许本地开发地址
if settings.cors_origins:
    _origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
else:
    _origins = ["http://localhost:3000", "http://localhost:8080", "http://localhost:9090"]
    logger.warning("CORS_ORIGINS not set; falling back to localhost only. Configure for production!")
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(webhook_router)
app.include_router(mobile_router)
app.include_router(admin_router)
app.include_router(public_router)


# ========== H5 验证版客户端（单文件，无构建步骤） ==========

_WEB_INDEX = pathlib.Path(__file__).parent / "web" / "index.html"
_WEB_I18N = pathlib.Path(__file__).parent / "web" / "i18n.js"
_WEB_ICONS_DIR = pathlib.Path(__file__).parent / "web" / "icons"


@app.get("/app", include_in_schema=False)
@app.get("/app/", include_in_schema=False)
async def h5_app() -> FileResponse:
    """H5 验证版前端：拍照 → 翻译 → 过敏原卡片。"""
    if not _WEB_INDEX.exists():
        raise HTTPException(status_code=404, detail="H5 client not found")
    return FileResponse(_WEB_INDEX, media_type="text/html; charset=utf-8")


@app.get("/app/i18n.js", include_in_schema=False)
async def h5_i18n() -> FileResponse:
    if not _WEB_I18N.exists():
        raise HTTPException(status_code=404, detail="H5 i18n not found")
    return FileResponse(_WEB_I18N, media_type="application/javascript; charset=utf-8")


app.mount("/app/icons", StaticFiles(directory=_WEB_ICONS_DIR), name="h5_icons")


@app.get("/favicon.ico", include_in_schema=False)
async def root_favicon() -> FileResponse:
    favicon = _WEB_ICONS_DIR / "favicon.ico"
    if not favicon.exists():
        raise HTTPException(status_code=404, detail="favicon not found")
    return FileResponse(favicon, media_type="image/x-icon")


@app.get("/apple-touch-icon.png", include_in_schema=False)
@app.get("/apple-touch-icon{rest}.png", include_in_schema=False)
async def root_apple_touch_icon(rest: str | None = None) -> FileResponse:
    """兼容 Safari 默认探测根路径 apple-touch-icon*.png，统一返回正式 180x180 图标。"""
    _ = rest  # 路径后缀不参与文件名拼接，固定返回正式图标，杜绝目录穿越
    icon = _WEB_ICONS_DIR / "apple-touch-icon.png"
    if not icon.exists():
        raise HTTPException(status_code=404, detail="apple-touch-icon not found")
    return FileResponse(icon, media_type="image/png")


@app.get("/", include_in_schema=False)
async def h5_root() -> RedirectResponse:
    return RedirectResponse(url="/app")


@app.get("/healthz")
async def healthz() -> dict:
    return {"status": "ok", "model": settings.gemini_model}


# Re-export 菜单上下文函数以保持 verify_bot.py 的 import 兼容
__all__ = ["app", "lifespan", "_save_menu_context", "_get_menu_context", "_clear_menu_context"]


if __name__ == "__main__":  # pragma: no cover
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
