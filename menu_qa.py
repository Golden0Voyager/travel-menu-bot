"""菜单上下文内的多轮问答（menu_context 30 分钟有效期内）。

用户发完菜单照片后，可以自由提问 "哪道最便宜?" / "适合不能吃辣的小孩?" / "3 号和 7 号比较一下"。
本模块用 menu_context (list[dict]) + 用户过敏原/偏好/目的地一起作为 Gemini 上下文，
返回 1-3 句简洁回答。

与 ai_engine 不同：
- 输入是文本（不是图片）
- 输出是自由叙事（无 schema）
- 不计入每日图片配额
"""

from __future__ import annotations

import logging

from google import genai
from google.genai import errors, types

from ai_engine import _build_http_options
from config import settings

logger = logging.getLogger(__name__)

_client = genai.Client(
    api_key=settings.gemini_api_key,
    http_options=_build_http_options(),
)

_PROMPT_TEMPLATE = """You are a Michelin chef + clinical dietitian + travel concierge. The user just
analyzed a menu via photo, and is now asking a follow-up question about it.

User's menu (recent, within 30 minutes):
{menu_summary}

User constraints:
- Allergens (HARD avoid):     {allergens}
- Disliked ingredients (soft): {dislikes}
- Liked flavors (positive):   {likes}
- Current location:           {destination}
- Answer in language:         {user_lang}

User's question: {question}

Answer concisely in {user_lang}:
- 1-3 sentences, conversational tone
- Reference dishes by their *original_name* (with translated_name in parentheses if useful)
  so the user can point to the same name on their physical menu
- Respect allergens absolutely; mention dislikes softly; favor likes
- If the question is unrelated to the menu, briefly say so and suggest sending a new photo
- Use WhatsApp markdown subset: *bold*, _italic_, no headers
- Total length under 600 characters
"""


def _format_menu_summary(dishes: list[dict]) -> str:
    """把 menu_context 的 list[dict] 压成 prompt 友好的一段文本。"""
    if not dishes:
        return "(empty)"
    lines = []
    for d in dishes:
        seq = d.get("seq")
        num = d.get("original_number")
        orig = d.get("original_name", "?")
        trans = d.get("translated_name", "?")
        safety = d.get("safety", "?")
        num_part = f" #{num}" if num else ""
        lines.append(f"  {seq}.{num_part} {orig} / {trans} [{safety}]")
    return "\n".join(lines)


async def answer_menu_question(
    question: str,
    dishes: list[dict],
    user_lang: str,
    allergens: str,
    likes: str | None = None,
    dislikes: str | None = None,
    destination_country: str | None = None,
) -> str:
    """单次 Gemini 文本调用，返回 1-3 句回答。失败返回友好提示字符串（不抛）。"""
    prompt = _PROMPT_TEMPLATE.format(
        menu_summary=_format_menu_summary(dishes),
        allergens=allergens or "none specified",
        dislikes=dislikes or "none",
        likes=likes or "none",
        destination=destination_country or "unknown",
        user_lang=user_lang,
        question=question,
    )
    try:
        response = await _client.aio.models.generate_content(
            model=settings.gemini_model,
            contents=[prompt],  # type: ignore[arg-type]
            config=types.GenerateContentConfig(temperature=0.4),
        )
    except errors.APIError as e:
        logger.exception("menu_qa api error code=%s", getattr(e, "code", "?"))
        code = getattr(e, "code", None)
        if code == 429:
            return "⚠️ AI 服务繁忙，请 1 分钟后再问。"
        return "⚠️ 暂时无法回答，请稍后重试。"
    except Exception:
        logger.exception("menu_qa unexpected error")
        return "⚠️ 回答生成异常，请稍后重试。"

    text = response.text
    if not text:
        logger.warning("menu_qa empty response")
        return "⚠️ 没能想出答案，能换个问法吗？"
    return text.strip()
