"""arq worker：异步下载 Twilio 图片 → 调 Gemini → 回传结果。

由 `arq worker.WorkerSettings` 启动。
"""
import asyncio
import logging

import aiohttp
from arq.connections import RedisSettings
from arq.worker import func
from twilio.rest import Client as TwilioClient

from ai_engine import analyze_menu_with_allergens
from config import settings
from logging_conf import setup_logging

logger = logging.getLogger(__name__)

_DOWNLOAD_TIMEOUT = aiohttp.ClientTimeout(total=10, connect=5)
_FRIENDLY_FAILURE = "⚠️ 菜单解析失败，请稍后再试或换一张更清晰的照片～"


async def _send_whatsapp(twilio: TwilioClient, to: str, body: str) -> None:
    """把同步 Twilio SDK 丢到线程池，避免阻塞 event loop。"""
    await asyncio.to_thread(
        twilio.messages.create,
        body=body,
        from_=settings.twilio_number,
        to=to,
    )


async def analyze_menu(ctx: dict, whatsapp_id: str, media_url: str, allergens: str) -> str:
    """核心任务：下载图片 → AI 研判 → 发回用户。"""
    session: aiohttp.ClientSession = ctx["http"]
    twilio: TwilioClient = ctx["twilio"]
    job_try = ctx.get("job_try", 1)
    max_tries = ctx.get("max_tries", 3)

    logger.info("analyze_menu start user=%s try=%d/%d", whatsapp_id, job_try, max_tries)

    # 1. 下载图片（Twilio media URL 需要 Basic Auth）
    try:
        auth = aiohttp.BasicAuth(settings.twilio_account_sid, settings.twilio_auth_token)
        async with session.get(media_url, auth=auth, timeout=_DOWNLOAD_TIMEOUT) as resp:
            if resp.status != 200:
                text = await resp.text()
                logger.warning("media download non-200 status=%s body=%s", resp.status, text[:200])
                raise RuntimeError(f"media download http {resp.status}")
            image_bytes = await resp.read()
    except Exception:
        logger.exception("media download failed user=%s url=%s", whatsapp_id, media_url)
        raise  # 让 arq 重试

    # 2. Gemini 推理（内部已做错误分类，不抛异常）
    report = await analyze_menu_with_allergens(image_bytes, allergens)

    # 3. 回发用户
    try:
        await _send_whatsapp(twilio, whatsapp_id, report)
    except Exception:
        logger.exception("twilio send failed user=%s", whatsapp_id)
        raise

    logger.info("analyze_menu done user=%s bytes=%d", whatsapp_id, len(report))
    return "ok"


async def _notify_final_failure(ctx: dict) -> None:
    """最后一次重试仍失败时，发"解析失败"给用户。"""
    status = ctx.get("job_status")
    if status != "failed":
        return
    job_try = ctx.get("job_try", 0)
    max_tries = ctx.get("max_tries", 3)
    if job_try < max_tries:
        return
    args = ctx.get("args") or []
    if not args:
        return
    whatsapp_id = args[0]
    try:
        await _send_whatsapp(ctx["twilio"], whatsapp_id, _FRIENDLY_FAILURE)
        logger.warning("notified user after final failure user=%s", whatsapp_id)
    except Exception:
        logger.exception("failure notification also failed user=%s", whatsapp_id)


async def on_startup(ctx: dict) -> None:
    setup_logging(settings.log_level)
    ctx["http"] = aiohttp.ClientSession()
    ctx["twilio"] = TwilioClient(settings.twilio_account_sid, settings.twilio_auth_token)
    logger.info("worker startup complete")


async def on_shutdown(ctx: dict) -> None:
    session: aiohttp.ClientSession = ctx.get("http")
    if session:
        await session.close()
    logger.info("worker shutdown complete")


async def on_job_end(ctx: dict) -> None:
    await _notify_final_failure(ctx)


class WorkerSettings:
    functions = [func(analyze_menu, timeout=60, max_tries=3, keep_result=300)]
    on_startup = on_startup
    on_shutdown = on_shutdown
    on_job_end = on_job_end
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    max_jobs = 5  # 单 worker 并发 Gemini 调用上限
    job_timeout = 90
