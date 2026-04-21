"""arq worker：异步下载 Twilio 图片 → 调 Gemini → 回传结果。

由 `arq worker.WorkerSettings` 启动。
"""
import asyncio
import logging
import re

import aiohttp
import redis.asyncio as aioredis
from arq.connections import RedisSettings
from arq.worker import func
from twilio.rest import Client as TwilioClient

from ai_engine import analyze_menu_with_allergens
from config import settings
from exchange_rate import get_exchange_rates
from i18n import t
from knowledge_base import build_grounding_context, load_all_dishes
from logging_conf import setup_logging
from phrase_generator import generate_ordering_phrases
from session_state import save_menu_context

logger = logging.getLogger(__name__)

_DOWNLOAD_TIMEOUT = aiohttp.ClientTimeout(total=10, connect=5)
_FRIENDLY_FAILURE = "⚠️ 菜单解析失败，请稍后再试或换一张更清晰的照片～"

# 匹配 "N. ..." 或 "- ..." 的菜单行（行首）
_DISH_LINE_RE = re.compile(r"^(?:\d+\.|[-*])\s+(.+)$", re.MULTILINE)
# 菜名应在这些分隔符之前结束
_DISH_NAME_SPLIT_RE = re.compile(r"[*✅⚠️·|：:]|  ")
_MAX_EXTRACTED_DISHES = 20


async def _send_whatsapp(twilio: TwilioClient, to: str, body: str) -> None:
    """把同步 Twilio SDK 丢到线程池。若 body 过长则自动切分。"""
    limit = 1500  # Twilio 严格限制 1600，我们留点余量
    if len(body) <= limit:
        await asyncio.to_thread(
            twilio.messages.create,
            body=body,
            from_=settings.twilio_number,
            to=to,
        )
        return

    # 长消息切分逻辑：按段落拆分
    parts = []
    current_part = ""
    for paragraph in body.split("\n"):
        if len(current_part) + len(paragraph) + 1 < limit:
            current_part += (paragraph + "\n")
        else:
            if current_part:
                parts.append(current_part.strip())
            # 如果单段就超过了 limit，强制硬切
            while len(paragraph) > limit:
                parts.append(paragraph[:limit])
                paragraph = paragraph[limit:]
            current_part = paragraph + "\n"
    if current_part:
        parts.append(current_part.strip())

    for i, p in enumerate(parts):
        header = f"({i+1}/{len(parts)})\n" if len(parts) > 1 else ""
        await asyncio.to_thread(
            twilio.messages.create,
            body=header + p,
            from_=settings.twilio_number,
            to=to,
        )
        await asyncio.sleep(0.5)  # 避免发送太快导致乱序


def _extract_dish_names(report: str) -> list[str]:
    """从菜单分析报告里抽菜名行（用于暂存，供后续 'order N' 关联）。"""
    candidates = []
    for m in _DISH_LINE_RE.finditer(report):
        rest = m.group(1).strip()
        # 剥首尾的 markdown 粗体标记
        rest = re.sub(r"^\*+|\*+$", "", rest).strip()
        # 菜名到第一个分隔符（*/✅/⚠️/·/双空格等）为止
        parts = _DISH_NAME_SPLIT_RE.split(rest, maxsplit=1)
        name = parts[0].strip().strip("*_ ")
        if 2 <= len(name) <= 60:
            candidates.append(name)
    # 去重保持顺序
    seen = set()
    unique = []
    for c in candidates:
        if c.lower() not in seen:
            seen.add(c.lower())
            unique.append(c)
        if len(unique) >= _MAX_EXTRACTED_DISHES:
            break
    return unique


async def analyze_menu(
    ctx: dict,
    whatsapp_id: str,
    media_url: str,
    allergens: str,
    target_lang: str = "en",
    home_currency: str = "USD",
) -> str:
    """核心任务：下载图片 → 读汇率 → AI 研判 → 发回用户。"""
    session: aiohttp.ClientSession = ctx["http"]
    twilio: TwilioClient = ctx["twilio"]
    rate_redis = ctx["rate_redis"]
    job_try = ctx.get("job_try", 1)
    max_tries = ctx.get("max_tries", 3)

    logger.info("analyze_menu start user=%s try=%d/%d lang=%s currency=%s",
                whatsapp_id, job_try, max_tries, target_lang, home_currency)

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

    # 2. 读取汇率
    exchange_rate = None
    if home_currency and home_currency != "IDR":
        rates = await get_exchange_rates(rate_redis)
        if rates:
            exchange_rate = rates.get(home_currency)

    # 3. 构建 grounding context（用 worker 启动时缓存的全量菜库）
    grounding = ctx.get("grounding_context")

    # 4. Gemini 推理（内部已做错误分类，不抛异常）
    report = await analyze_menu_with_allergens(
        image_bytes, allergens, target_lang, home_currency, exchange_rate, grounding,
    )
    report = report + t("disclaimer", target_lang)

    # 4. 回发用户
    try:
        await _send_whatsapp(twilio, whatsapp_id, report)
    except Exception:
        logger.exception("twilio send failed user=%s", whatsapp_id)
        raise

    # 5. 暂存菜名列表供后续 'order N' 指令使用
    try:
        dish_names = _extract_dish_names(report)
        if dish_names:
            await save_menu_context(rate_redis, whatsapp_id, dish_names)
            logger.info("menu context saved user=%s dishes=%d", whatsapp_id, len(dish_names))
    except Exception:
        logger.exception("save menu context failed user=%s", whatsapp_id)  # 非关键，不 raise

    logger.info("analyze_menu done user=%s bytes=%d", whatsapp_id, len(report))
    return "ok"


async def generate_phrase(
    ctx: dict,
    whatsapp_id: str,
    dish_names: list[str],
    allergens: str,
    destination_lang: str = "id",
    user_lang: str = "en",
) -> str:
    """点餐话术生成任务：调 Gemini → 发回用户。"""
    twilio: TwilioClient = ctx["twilio"]
    logger.info("generate_phrase start user=%s dishes=%d dest=%s",
                whatsapp_id, len(dish_names), destination_lang)

    report = await generate_ordering_phrases(
        dish_names, allergens, destination_lang, user_lang,
    )

    try:
        await _send_whatsapp(twilio, whatsapp_id, report)
    except Exception:
        logger.exception("twilio send failed (phrase) user=%s", whatsapp_id)
        raise

    logger.info("generate_phrase done user=%s", whatsapp_id)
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
    ctx["http"] = aiohttp.ClientSession(trust_env=True)
    ctx["twilio"] = TwilioClient(settings.twilio_account_sid, settings.twilio_auth_token)
    ctx["rate_redis"] = aioredis.from_url(settings.redis_url, decode_responses=True)

    # 预加载知识库到内存，构建 grounding context（25-200 道菜完全可放 prompt）
    try:
        dishes = load_all_dishes()
        ctx["grounding_context"] = build_grounding_context(dishes) if dishes else None
        logger.info("knowledge base loaded: %d dishes", len(dishes))
    except Exception:
        logger.exception("knowledge base load failed; grounding disabled")
        ctx["grounding_context"] = None

    logger.info("worker startup complete")


async def on_shutdown(ctx: dict) -> None:
    session: aiohttp.ClientSession = ctx.get("http")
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
