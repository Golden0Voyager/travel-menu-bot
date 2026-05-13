"""共享菜单分析逻辑：被 main.py 的 BackgroundTasks 直接调用，也被 worker.py 的 arq 任务包装。

设计：所有函数接收显式参数（aiohttp 会话、Twilio 客户端、汇率等），不依赖任何调度框架 ctx，
让 FastAPI BackgroundTasks 和 arq worker 两种部署形态都能复用。
"""
from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Awaitable, Callable

import aiohttp
from twilio.rest import Client as TwilioClient

from ai_engine import analyze_menu_with_allergens
from config import settings
from i18n import t
from phrase_generator import generate_ordering_phrases

logger = logging.getLogger(__name__)

_DOWNLOAD_TIMEOUT = aiohttp.ClientTimeout(total=10, connect=5)
_DISH_LINE_RE = re.compile(r"^(?:\d+\.|[-*])\s+(.+)$", re.MULTILINE)
_DISH_NAME_SPLIT_RE = re.compile(r"[*✅⚠️·|：:]|  ")
_MAX_EXTRACTED_DISHES = 20
_TWILIO_MSG_LIMIT = 1500  # Twilio 严格 1600，留点余量

FRIENDLY_FAILURE = "⚠️ 菜单解析失败，请稍后再试或换一张更清晰的照片～"


async def send_whatsapp(twilio: TwilioClient, to: str, body: str) -> None:
    """把同步 Twilio SDK 丢到线程池。长消息按段落自动切分发送。"""
    if len(body) <= _TWILIO_MSG_LIMIT:
        await asyncio.to_thread(
            twilio.messages.create, body=body, from_=settings.twilio_number, to=to,
        )
        return

    # 长消息按段落拆分
    parts: list[str] = []
    current_part = ""
    for paragraph in body.split("\n"):
        if len(current_part) + len(paragraph) + 1 < _TWILIO_MSG_LIMIT:
            current_part += (paragraph + "\n")
        else:
            if current_part:
                parts.append(current_part.strip())
            while len(paragraph) > _TWILIO_MSG_LIMIT:
                parts.append(paragraph[:_TWILIO_MSG_LIMIT])
                paragraph = paragraph[_TWILIO_MSG_LIMIT:]
            current_part = paragraph + "\n"
    if current_part:
        parts.append(current_part.strip())

    for i, p in enumerate(parts):
        header = f"({i+1}/{len(parts)})\n" if len(parts) > 1 else ""
        await asyncio.to_thread(
            twilio.messages.create,
            body=header + p, from_=settings.twilio_number, to=to,
        )
        await asyncio.sleep(0.5)


def extract_dish_names(report: str) -> list[str]:
    """从菜单分析报告里抽菜名行，用于后续 'order N' 关联。"""
    candidates: list[str] = []
    for m in _DISH_LINE_RE.finditer(report):
        rest = m.group(1).strip()
        rest = re.sub(r"^\*+|\*+$", "", rest).strip()
        parts = _DISH_NAME_SPLIT_RE.split(rest, maxsplit=1)
        name = parts[0].strip().strip("*_ ")
        if 2 <= len(name) <= 60:
            candidates.append(name)
    seen: set[str] = set()
    unique: list[str] = []
    for c in candidates:
        if c.lower() not in seen:
            seen.add(c.lower())
            unique.append(c)
        if len(unique) >= _MAX_EXTRACTED_DISHES:
            break
    return unique


async def download_twilio_media(http: aiohttp.ClientSession, url: str) -> bytes:
    """下载 Twilio 媒体文件（需要 BasicAuth）。"""
    auth = aiohttp.BasicAuth(settings.twilio_account_sid, settings.twilio_auth_token)
    async with http.get(url, auth=auth, timeout=_DOWNLOAD_TIMEOUT) as resp:
        if resp.status != 200:
            text = await resp.text()
            logger.warning("media download non-200 status=%s body=%s", resp.status, text[:200])
            raise RuntimeError(f"media download http {resp.status}")
        return await resp.read()


async def analyze_and_reply(
    http: aiohttp.ClientSession,
    twilio: TwilioClient,
    whatsapp_id: str,
    media_url: str,
    allergens: str,
    target_lang: str,
    home_currency: str,
    exchange_rate: float | None,
    grounding: str | None,
    on_dishes_extracted: Callable[[str, list[str]], Awaitable[None]] | None = None,
) -> str:
    """核心流程：下载图片 → Gemini 推理 → 发回用户 → 抽菜名供后续点餐用。

    on_dishes_extracted 回调让调用方决定菜名怎么存（Redis / 内存 dict 都行）。
    """
    logger.info(
        "analyze_and_reply start user=%s lang=%s currency=%s",
        whatsapp_id, target_lang, home_currency,
    )

    image_bytes = await download_twilio_media(http, media_url)
    report = await analyze_menu_with_allergens(
        image_bytes, allergens, target_lang, home_currency, exchange_rate, grounding,
    )
    report = report + t("disclaimer", target_lang)

    await send_whatsapp(twilio, whatsapp_id, report)

    if on_dishes_extracted:
        dish_names = extract_dish_names(report)
        if dish_names:
            try:
                await on_dishes_extracted(whatsapp_id, dish_names)
                logger.info("menu context saved user=%s dishes=%d", whatsapp_id, len(dish_names))
            except Exception:
                logger.exception("save menu context failed user=%s", whatsapp_id)

    logger.info("analyze_and_reply done user=%s bytes=%d", whatsapp_id, len(report))
    return report


async def generate_phrase_and_reply(
    twilio: TwilioClient,
    whatsapp_id: str,
    dish_names: list[str],
    allergens: str,
    destination_lang: str,
    user_lang: str,
) -> None:
    """点餐话术生成 → 发回用户。"""
    logger.info(
        "generate_phrase_and_reply start user=%s dishes=%d dest=%s",
        whatsapp_id, len(dish_names), destination_lang,
    )
    report = await generate_ordering_phrases(
        dish_names, allergens, destination_lang, user_lang,
    )
    await send_whatsapp(twilio, whatsapp_id, report)
    logger.info("generate_phrase_and_reply done user=%s", whatsapp_id)


async def notify_failure(twilio: TwilioClient, whatsapp_id: str) -> None:
    """所有路径最终失败时给用户友好提示。"""
    try:
        await send_whatsapp(twilio, whatsapp_id, FRIENDLY_FAILURE)
    except Exception:
        logger.exception("failure notification also failed user=%s", whatsapp_id)
