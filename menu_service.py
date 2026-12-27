"""共享菜单分析逻辑：被 main.py 的 BackgroundTasks 直接调用，也被 worker.py 的 arq 任务包装。

设计：所有函数接收显式参数（aiohttp 会话、Twilio 客户端、汇率等），不依赖任何调度框架 ctx，
让 FastAPI BackgroundTasks 和 arq worker 两种部署形态都能复用。
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

import aiohttp
from twilio.rest import Client as TwilioClient

import renderer
from ai_engine import ImageType, analyze_visual
from config import settings
from i18n import t
from phrase_generator import generate_ordering_phrases

logger = logging.getLogger(__name__)

_DOWNLOAD_TIMEOUT = aiohttp.ClientTimeout(total=10, connect=5)
_TWILIO_MSG_LIMIT = 1500  # Twilio 严格 1600，留点余量

FRIENDLY_FAILURE = "⚠️ 菜单解析失败，请稍后再试或换一张更清晰的照片～"


async def send_whatsapp(twilio: TwilioClient, to: str, body: str) -> None:
    """把同步 Twilio SDK 丢到线程池。长消息按段落自动切分发送。"""
    if len(body) <= _TWILIO_MSG_LIMIT:
        await asyncio.to_thread(
            twilio.messages.create,
            body=body,
            from_=settings.twilio_number,
            to=to,
        )
        return

    # 长消息按段落拆分
    parts: list[str] = []
    current_part = ""
    for paragraph in body.split("\n"):
        if len(current_part) + len(paragraph) + 1 < _TWILIO_MSG_LIMIT:
            current_part += paragraph + "\n"
        else:
            if current_part:
                parts.append(current_part.strip())
            while len(paragraph) > _TWILIO_MSG_LIMIT:
                parts.append(paragraph[:_TWILIO_MSG_LIMIT])
                paragraph = paragraph[_TWILIO_MSG_LIMIT:]
            current_part = paragraph + "\n"
    # 循环至少执行一次且每轮都会以 "\n" 结尾，current_part 在此必然非空
    parts.append(current_part.strip())

    for i, p in enumerate(parts):
        header = f"({i + 1}/{len(parts)})\n" if len(parts) > 1 else ""
        await asyncio.to_thread(
            twilio.messages.create,
            body=header + p,
            from_=settings.twilio_number,
            to=to,
        )
        await asyncio.sleep(0.5)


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
    destination_country: str | None = None,
    phone_country_hint: str | None = None,
    disliked_ingredients: str | None = None,
    liked_flavors: str | None = None,
    on_dishes_extracted: Callable[[str, list[dict]], Awaitable[None]] | None = None,
) -> None:
    """全程陪餐入口：下载图片 → analyze_visual 判别 menu/dish/bill →
    render_visual_report 渲染 → 发回用户 → 仅在 MENU 时写 dishes 上下文。

    location 三层信号叠加：bill OCR > destination_country > phone_country_hint。
    用户偏好（disliked_ingredients/liked_flavors 软约束）也通过 ai_engine.analyze_visual
    注入到 Gemini system prompt 中。

    错误路径（ai_engine 返回 str）会附加 photo_tips_short 帮用户下次拍得更好。
    on_dishes_extracted 收 list[dict]（仅菜单类型触发），dish / bill / unknown 都不写。
    """
    logger.info(
        "analyze_and_reply start user=%s lang=%s currency=%s dest=%s phone_hint=%s",
        whatsapp_id,
        target_lang,
        home_currency,
        destination_country,
        phone_country_hint,
    )

    image_bytes = await download_twilio_media(http, media_url)
    result = await analyze_visual(
        image_bytes,
        allergens,
        target_lang,
        home_currency,
        exchange_rate,
        grounding,
        destination_country=destination_country,
        phone_country_hint=phone_country_hint,
        disliked_ingredients=disliked_ingredients,
        liked_flavors=liked_flavors,
    )

    # 错误路径：ai_engine 返回 str（friendly message）。附加精简拍照 tips。
    if isinstance(result, str):
        message = result + t("photo_tips_short", target_lang)
        await send_whatsapp(twilio, whatsapp_id, message)
        logger.info("analyze_and_reply forwarded engine error user=%s", whatsapp_id)
        return

    # 成功路径：result 是 VisualReport，按 image_type 分发渲染
    text = renderer.render_visual_report(result, target_lang)
    await send_whatsapp(twilio, whatsapp_id, text)
    logger.info(
        "analyze_and_reply rendered user=%s image_type=%s bytes=%d",
        whatsapp_id,
        result.image_type.value,
        len(text),
    )

    # Phase 3：持久化分析结果到数据库（尽力而为，失败不影响主流程）
    try:
        import database as _db

        profile = _db.get_user_profile(whatsapp_id)
        if profile:
            from services.shared_core import persist_analysis_result

            persist_analysis_result(profile["id"], result, text)
    except Exception:
        logger.exception("persist analysis result failed user=%s", whatsapp_id)

    # 只有菜单类型才写入 menu_context；dish/bill/unknown 都不写
    if on_dishes_extracted and result.image_type == ImageType.MENU and result.menu_report is not None:
        dishes_for_context = [
            {
                "seq": d.seq,
                "original_number": d.original_number,
                "original_name": d.original_name,
                "translated_name": d.translated_name,
                "safety": d.safety.value,
            }
            for d in result.menu_report.dishes
        ]
        try:
            await on_dishes_extracted(whatsapp_id, dishes_for_context)
            logger.info(
                "menu context saved user=%s dishes=%d",
                whatsapp_id,
                len(dishes_for_context),
            )
        except Exception:
            logger.exception("save menu context failed user=%s", whatsapp_id)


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
        whatsapp_id,
        len(dish_names),
        destination_lang,
    )
    report = await generate_ordering_phrases(
        dish_names,
        allergens,
        destination_lang,
        user_lang,
    )
    await send_whatsapp(twilio, whatsapp_id, report)
    logger.info("generate_phrase_and_reply done user=%s", whatsapp_id)


async def generate_dish_lore_and_reply(
    twilio: TwilioClient,
    whatsapp_id: str,
    dish: dict,
    user_allergens: str,
    user_lang: str,
) -> None:
    """tell N 命令的处理：调 dish_lore 生成菜品背景介绍并回发。"""
    from dish_lore import generate_dish_lore

    logger.info(
        "generate_dish_lore_and_reply start user=%s dish=%s lang=%s",
        whatsapp_id,
        dish.get("original_name"),
        user_lang,
    )
    report = await generate_dish_lore(
        original_name=dish["original_name"],
        translated_name=dish["translated_name"],
        user_lang=user_lang,
        allergens=user_allergens,
    )
    await send_whatsapp(twilio, whatsapp_id, report)
    logger.info("generate_dish_lore_and_reply done user=%s", whatsapp_id)


async def generate_menu_qa_and_reply(
    twilio: TwilioClient,
    whatsapp_id: str,
    question: str,
    dishes: list[dict],
    user_lang: str,
    allergens: str,
    likes: str | None = None,
    dislikes: str | None = None,
    destination_country: str | None = None,
) -> None:
    """多轮问答：菜单上下文 30 分钟内允许用户自由提问。

    复用 menu_qa.answer_menu_question 调一次轻量 Gemini 文本调用，
    返回 1-3 句简洁回答。不计入每日图片配额。
    """
    from menu_qa import answer_menu_question

    logger.info(
        "generate_menu_qa_and_reply start user=%s question_len=%d dishes=%d",
        whatsapp_id,
        len(question),
        len(dishes),
    )
    reply = await answer_menu_question(
        question=question,
        dishes=dishes,
        user_lang=user_lang,
        allergens=allergens,
        likes=likes,
        dislikes=dislikes,
        destination_country=destination_country,
    )
    await send_whatsapp(twilio, whatsapp_id, reply)
    logger.info("generate_menu_qa_and_reply done user=%s", whatsapp_id)


async def notify_failure(twilio: TwilioClient, whatsapp_id: str) -> None:
    """所有路径最终失败时给用户友好提示。"""
    try:
        await send_whatsapp(twilio, whatsapp_id, FRIENDLY_FAILURE)
    except Exception:
        logger.exception("failure notification also failed user=%s", whatsapp_id)
