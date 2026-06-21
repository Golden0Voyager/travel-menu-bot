"""点餐话术生成：当地语 + 音译 + 过敏声明卡。

调 Gemini 生成，用户拿着手机直接给服务员看/说。
"""

import logging

from google.genai import errors, types

from ai_engine import _client
from config import settings

logger = logging.getLogger(__name__)


# 目的地常见语言：印尼语（印尼/马来西亚类似）、泰语、越南语、菲律宾语
_DESTINATION_LANGUAGES = {
    "id": "Indonesian (Bahasa Indonesia)",
    "ms": "Malay (Bahasa Melayu)",
    "th": "Thai",
    "vi": "Vietnamese",
    "tl": "Filipino (Tagalog)",
    "km": "Khmer",
}


def _build_phrase_prompt(
    dish_names: list[str],
    allergens: str,
    destination_lang: str = "id",
    user_lang: str = "en",
) -> str:
    dest_name = _DESTINATION_LANGUAGES.get(destination_lang, "Indonesian")
    dishes_block = "\n".join(f"- {name}" for name in dish_names)
    return (
        f"Role: You are a bilingual ordering assistant helping a tourist order food.\n"
        f"Tourist's language: {user_lang}\n"
        f"Destination language: {dest_name}\n"
        f"Tourist's allergens: [{allergens}]\n\n"
        f"Dishes the tourist wants to order:\n{dishes_block}\n\n"
        f"Produce for EACH dish:\n"
        f"1. Polite ordering phrase in {dest_name} (include the dish name + any "
        f"'no {allergens}' modification)\n"
        f"2. Phonetic transliteration in Latin script (help the tourist pronounce it)\n"
        f"3. Translation back in {user_lang} so the tourist knows what they said\n\n"
        f"At the end, produce ONE *allergy alert card* the tourist can show to "
        f"restaurant staff: a single sentence in {dest_name} explaining the allergens "
        f"and asking the staff to avoid them. Also show the {user_lang} translation.\n\n"
        "WhatsApp formatting:\n"
        "- *Bold* for section titles\n"
        "- _Italic_ for transliteration\n"
        "- Use emoji 🗣️ for ordering phrases, ⚠️ for allergy card\n"
        "- No markdown headers (# ##)\n"
        "- Keep total under 1500 chars"
    )


async def generate_ordering_phrases(
    dish_names: list[str],
    allergens: str,
    destination_lang: str = "id",
    user_lang: str = "en",
) -> str:
    """调 Gemini 生成点餐话术。失败返回用户友好提示。"""
    if not dish_names:
        return "⚠️ 未识别到要点的菜。请回复 `order 1,2` 选择菜单中的菜。"

    try:
        response = await _client.aio.models.generate_content(
            model=settings.gemini_model,
            contents=[_build_phrase_prompt(dish_names, allergens, destination_lang, user_lang)],  # type: ignore[arg-type]
            config=types.GenerateContentConfig(temperature=0.4),
        )
    except errors.APIError as e:
        logger.exception("gemini api error code=%s", getattr(e, "code", "?"))
        code = getattr(e, "code", None)
        if code == 429:
            return "⚠️ AI 服务当前繁忙，请 1 分钟后重试。"
        return "⚠️ 话术生成失败，请稍后重试。"
    except Exception:
        logger.exception("phrase generation unexpected error")
        return "⚠️ 话术生成异常，请稍后重试。"

    text = response.text
    if not text:
        return "⚠️ 未能生成话术，请换个菜名或稍后重试。"
    return text


def supported_destination_languages() -> list[str]:
    return list(_DESTINATION_LANGUAGES.keys())
