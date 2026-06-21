"""菜品背景知识生成（tell N 命令的核心）。

按原文菜名 + 译文 + 用户语言调用 Gemini，输出 5 个维度的全景介绍：
食材/烹饪、历史起源、地理风土、文化宗教、旅客小贴士。

与 ai_engine 不同，本模块不走 schema —— 输出是自由叙事，
schema 反而会限制文化表达的丰富性。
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

_PROMPT_TEMPLATE = """You are a Michelin chef, cultural anthropologist, and travel guide.

Dish: {original_name} (translation: {translated_name})
Output language: {user_lang}
User's allergens: {allergens}

Write a structured introduction in {user_lang}, covering these 5 sections in order. Total length ~1200 characters.

1. *🍳 Ingredients & Cooking* — key ingredients (especially hidden ones), cooking technique, regional preparation variants
2. *📜 Origin & History* — origin story, how the dish evolved into its current form
3. *🗺️ Regional Style* — concrete examples of how this dish differs across regions / cities / islands
4. *🛕 Cultural Context* — religious significance, festive occasions, social rituals, who typically eats it
5. *💡 Traveler Tips* — typical price range in local currency, ideal pairings (drinks/sides), hygiene caution, ordering etiquette

WhatsApp Formatting Rules:
- Use *bold* for section headers and key terms
- Use _italic_ for cultural / dialectal terms
- DO NOT use markdown headers (# or ##)
- Keep total length under 1300 characters

If this dish potentially conflicts with the user's allergens ({allergens}), end with a one-line *⚠️ Allergen Note*.
"""


async def generate_dish_lore(
    original_name: str,
    translated_name: str,
    user_lang: str,
    allergens: str,
) -> str:
    """单次 Gemini 调用，返回 WhatsApp 友好的菜品背景介绍。

    失败路径返回面向用户的提示字符串（不抛）。
    """
    prompt = _PROMPT_TEMPLATE.format(
        original_name=original_name,
        translated_name=translated_name,
        user_lang=user_lang,
        allergens=allergens or "none specified",
    )
    try:
        response = await _client.aio.models.generate_content(
            model=settings.gemini_model,
            contents=[prompt],  # type: ignore[arg-type]
            config=types.GenerateContentConfig(temperature=0.6),
        )
    except errors.APIError as e:
        logger.exception("dish_lore api error code=%s", getattr(e, "code", "?"))
        return "⚠️ 暂时无法获取菜品背景，请稍后重试。"
    except Exception:
        logger.exception("dish_lore unexpected error")
        return "⚠️ 菜品背景生成异常，请稍后重试。"

    text = response.text
    if not text:
        logger.warning("dish_lore empty response")
        return "⚠️ 未能生成菜品介绍，请稍后重试。"
    return text
