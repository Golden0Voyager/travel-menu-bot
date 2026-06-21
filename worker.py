"""arq worker：异步包装 menu_service 的核心逻辑。

由 `arq worker.WorkerSettings` 启动。仅作为 menu_service 在 Redis 队列模式下的薄包装层 ——
本分支默认走 FastAPI BackgroundTasks（main.py 直调 menu_service），保留这条路径方便 revert。
"""

import logging

import aiohttp
import redis.asyncio as aioredis
from arq.connections import RedisSettings
from arq.worker import func
from twilio.rest import Client as TwilioClient

import menu_service
from config import settings
from exchange_rate import get_exchange_rates
from i18n import t  # noqa: F401  (保留导入避免误删除 i18n 模板)
from knowledge_base import build_grounding_context, load_all_dishes
from logging_conf import setup_logging
from session_state import save_menu_context

logger = logging.getLogger(__name__)


async def analyze_menu(
    ctx: dict,
    whatsapp_id: str,
    media_url: str,
    allergens: str,
    target_lang: str = "en",
    home_currency: str = "USD",
) -> str:
    """arq 任务：拆 ctx → 取汇率 → 调 menu_service → 用 Redis 存菜名。"""
    http: aiohttp.ClientSession = ctx["http"]
    twilio: TwilioClient = ctx["twilio"]
    rate_redis = ctx["rate_redis"]
    job_try = ctx.get("job_try", 1)
    max_tries = ctx.get("max_tries", 3)
    logger.info("analyze_menu start user=%s try=%d/%d", whatsapp_id, job_try, max_tries)

    exchange_rate = None
    if home_currency and home_currency != "IDR":
        rates = await get_exchange_rates(rate_redis)
        if rates:
            exchange_rate = rates.get(home_currency)

    async def _save_to_redis(wid: str, dishes: list[dict]) -> None:
        dish_names = [d.get("original_name", "") for d in dishes]
        await save_menu_context(rate_redis, wid, dish_names)

    await menu_service.analyze_and_reply(
        http=http,
        twilio=twilio,
        whatsapp_id=whatsapp_id,
        media_url=media_url,
        allergens=allergens,
        target_lang=target_lang,
        home_currency=home_currency,
        exchange_rate=exchange_rate,
        grounding=ctx.get("grounding_context"),
        on_dishes_extracted=_save_to_redis,
    )
    return "ok"


async def generate_phrase(
    ctx: dict,
    whatsapp_id: str,
    dish_names: list[str],
    allergens: str,
    destination_lang: str = "id",
    user_lang: str = "en",
) -> str:
    """arq 任务：薄包装，转发到 menu_service。"""
    twilio: TwilioClient = ctx["twilio"]
    await menu_service.generate_phrase_and_reply(
        twilio=twilio,
        whatsapp_id=whatsapp_id,
        dish_names=dish_names,
        allergens=allergens,
        destination_lang=destination_lang,
        user_lang=user_lang,
    )
    return "ok"


async def _notify_final_failure(ctx: dict) -> None:
    """最后一次重试仍失败时通知用户。"""
    if ctx.get("job_status") != "failed":
        return
    if ctx.get("job_try", 0) < ctx.get("max_tries", 3):
        return
    args = ctx.get("args") or []
    if not args:
        return
    whatsapp_id = args[0]
    await menu_service.notify_failure(ctx["twilio"], whatsapp_id)
    logger.warning("notified user after final failure user=%s", whatsapp_id)


async def on_startup(ctx: dict) -> None:
    setup_logging(settings.log_level)
    ctx["http"] = aiohttp.ClientSession(trust_env=True)
    ctx["twilio"] = TwilioClient(settings.twilio_account_sid, settings.twilio_auth_token)
    ctx["rate_redis"] = aioredis.from_url(settings.redis_url, decode_responses=True)

    try:
        dishes = load_all_dishes()
        ctx["grounding_context"] = build_grounding_context(dishes) if dishes else None
        logger.info("knowledge base loaded: %d dishes", len(dishes))
    except Exception:
        logger.exception("knowledge base load failed; grounding disabled")
        ctx["grounding_context"] = None

    logger.info("worker startup complete")


async def on_shutdown(ctx: dict) -> None:
    session: aiohttp.ClientSession | None = ctx.get("http")
    if session:
        await session.close()
    rate_redis = ctx.get("rate_redis")
    if rate_redis:
        await rate_redis.close()
    logger.info("worker shutdown complete")


async def on_job_end(ctx: dict) -> None:
    await _notify_final_failure(ctx)


class WorkerSettings:
    functions = [
        func(analyze_menu, timeout=60, max_tries=3, keep_result=300),
        func(generate_phrase, timeout=45, max_tries=2, keep_result=300),
    ]
    on_startup = on_startup
    on_shutdown = on_shutdown
    on_job_end = on_job_end
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    max_jobs = 5
    job_timeout = 90
