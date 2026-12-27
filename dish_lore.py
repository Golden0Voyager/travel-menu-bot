"""菜品背景知识生成（WhatsApp `tell N` 与 H5 菜品背景共用）。

按原文菜名 + 译文 + 用户语言输出 5 个维度的全景介绍：
食材与常见配方/做法、历史起源、地域差异、文化背景、旅客小贴士。

与 ai_engine 不同，本模块不走 schema —— 输出是自由叙事，
schema 反而会限制文化表达的丰富性。主后端按 settings.vision_provider 决定，
失败时自动切换 Gemini / ModelScope 另一后端。
"""

from __future__ import annotations

import logging

import httpx
from google import genai
from google.genai import errors, types

from ai_engine import _build_http_options, _call_modelscope_chat
from config import settings

logger = logging.getLogger(__name__)

_client = genai.Client(
    api_key=settings.gemini_api_key or "unconfigured-gemini-key",
    http_options=_build_http_options(),
)

LORE_UNAVAILABLE_TEXT = "⚠️ 暂时无法获取菜品背景，请稍后重试。"

_PROMPT_TEMPLATE = """You are a Michelin chef, cultural anthropologist, and travel guide.

Dish: {original_name} (translation: {translated_name})
Output language: {user_lang}
User's allergens: {allergens}

Write a structured introduction in {user_lang}, covering these 5 sections in order. Total length ~1200 characters.

1. *🍳 Ingredients & Cooking* — key ingredients (especially hidden ones), common recipe and cooking technique, regional preparation variants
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


def _lore_backends() -> list[str]:
    """按服务器主后端排序；保留另一后端作为配额/限流时的兜底。"""
    if settings.vision_provider == "modelscope" and settings.modelscope_api_key:
        return ["modelscope", "gemini"]
    backends = ["gemini"]
    if settings.modelscope_api_key:
        backends.append("modelscope")
    return backends


async def _generate_via_gemini(prompt: str) -> str:
    if not settings.gemini_api_key:
        raise RuntimeError("gemini api key missing")
    response = await _client.aio.models.generate_content(
        model=settings.gemini_model,
        contents=[prompt],  # type: ignore[arg-type]
        config=types.GenerateContentConfig(temperature=0.6),
    )
    return (response.text or "").strip()


async def _generate_via_modelscope(prompt: str) -> str:
    messages = [
        {"role": "system", "content": "You write rich dish background stories for travelers."},
        {"role": "user", "content": prompt},
    ]
    return (await _call_modelscope_chat(messages, settings.modelscope_model)).strip()


async def generate_dish_lore(
    original_name: str,
    translated_name: str,
    user_lang: str,
    allergens: str,
) -> str:
    """生成菜品背景介绍；主后端失败自动切换另一后端，最终失败返回友好提示。"""
    prompt = _PROMPT_TEMPLATE.format(
        original_name=original_name,
        translated_name=translated_name,
        user_lang=user_lang,
        allergens=allergens or "none specified",
    )
    generators = {"modelscope": _generate_via_modelscope, "gemini": _generate_via_gemini}
    for backend in _lore_backends():
        try:
            text = await generators[backend](prompt)
        except errors.APIError as e:
            logger.exception("dish_lore %s api error code=%s", backend, getattr(e, "code", "?"))
            continue
        except httpx.HTTPStatusError as e:
            logger.exception("dish_lore %s http error code=%s", backend, e.response.status_code)
            continue
        except Exception:
            logger.exception("dish_lore %s unexpected error", backend)
            continue
        if text:
            return text
        logger.warning("dish_lore %s empty response", backend)
    return LORE_UNAVAILABLE_TEXT
