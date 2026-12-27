"""点餐话术生成器：当地语言 + 音译 + 英文 + 用户语言对照，附过敏提醒卡。"""

import json
import logging
from typing import Any

import httpx
from google.genai import errors, types
from pydantic import BaseModel, Field

from ai_engine import _call_modelscope_chat, _client
from config import settings

logger = logging.getLogger(__name__)

# 与 config.Settings.supported_languages 对齐的英文语言名（用于提示词与 phrase_text 标签）
_LANGUAGE_NAMES = {
    "en": "English",
    "zh": "Simplified Chinese",
    "zh-tw": "Traditional Chinese",
    "ja": "Japanese",
    "ko": "Korean",
    "es": "Spanish",
    "de": "German",
    "fr": "French",
    "ru": "Russian",
    "it": "Italian",
    "pt": "Portuguese",
    "nl": "Dutch",
    "pl": "Polish",
    "sv": "Swedish",
    "da": "Danish",
    "no": "Norwegian",
    "fi": "Finnish",
    "cs": "Czech",
    "hu": "Hungarian",
    "el": "Greek",
    "tr": "Turkish",
    "uk": "Ukrainian",
    "ar": "Arabic",
    "he": "Hebrew",
    "hi": "Hindi",
    "vi": "Vietnamese",
    "th": "Thai",
    "id": "Indonesian",
    "ms": "Malay",
    "tl": "Filipino",
}


class PhraseBlock(BaseModel):
    local_text: str = ""
    transliteration: str = ""
    english_text: str = ""
    user_text: str = ""


class PhraseItem(PhraseBlock):
    original_name: str = ""


class PhraseLLMOutput(BaseModel):
    local_language_code: str = ""
    local_language_name: str = ""
    items: list[PhraseItem] = Field(default_factory=list)
    allergy_card: PhraseBlock | None = None


class PhraseResult(PhraseLLMOutput):
    user_language_code: str = ""
    user_language_name: str = ""
    phrase_text: str = ""


def _failure(message: str) -> PhraseResult:
    return PhraseResult(phrase_text=message)


def _build_phrase_prompt(
    dish_names: list[str],
    allergens: str | None,
    user_lang: str = "zh",
    dish_translations: list[str] | None = None,
    destination_country: str | None = None,
) -> str:
    allergens_list = (allergens or "").strip() or "none"
    normalized_user_lang = (user_lang or "zh").strip().lower()
    user_language = _LANGUAGE_NAMES.get(normalized_user_lang, normalized_user_lang.upper() or "English")
    translations = dish_translations or []
    dishes_block = []
    for idx, name in enumerate(dish_names):
        translated = translations[idx].strip() if idx < len(translations) and translations[idx] else ""
        line = f"{idx + 1}. Original name: {name}"
        if translated:
            line += f" | Translated name: {translated}"
        dishes_block.append(line)

    return (
        "Role: You are a multilingual ordering assistant helping a traveler order food.\n"
        "The traveler is in a foreign restaurant and will show the phone to the waiter.\n"
        f"Traveler's language: {user_language} (code: {normalized_user_lang})\n"
        f"Traveler's allergens: [{allergens_list}]\n"
        f"Destination country/region (may be empty): {destination_country or 'unknown'}\n\n"
        "Dishes the traveler wants to order:\n"
        + "\n".join(dishes_block)
        + "\n\n"
        "Infer the restaurant's local language from the dish's original name and the destination "
        "country/region (for example Thai for Thai script or Thailand); it can be any language, not only "
        "English or Chinese.\n"
        "Produce for EACH dish:\n"
        "- original_name: the dish's original name exactly as given\n"
        "- local_text: a short, polite spoken ordering phrase in the local language using native script "
        "that ONLY orders the dish (polite request + dish name, e.g. 'One Pad Thai, please' in local script). "
        "NEVER put allergen names, exclusions or dietary restrictions inside items local_text\n"
        "- transliteration: pronunciation guide in Latin script\n"
        "- english_text: accurate English translation of local_text (pure ordering phrase only)\n"
        f"- user_text: accurate translation of local_text in {user_language} "
        "(pure ordering phrase only; if the traveler's language is English, copy english_text)\n\n"
        "NEVER include allergens, 'no ...' exclusions or 'without ...' clauses in items local_text; "
        "keep the ordering phrase short so it can be shown directly to the waiter.\n"
        "Put ALL allergen avoidance communication into the separate allergy_card instead: allergy_card "
        "must be one complete, polite and clear sentence in the local language that explicitly names "
        f"EVERY allergen from [{allergens_list}] and asks the staff not to include them (or states the "
        "allergy clearly so they avoid them). Never omit, weaken or merge any allergen in allergy_card. "
        "Provide allergy_card with local_text, transliteration, english_text and user_text. "
        "If the traveler has no allergens, simply order politely and set allergy_card to null.\n"
        "Set local_language_code to an ISO 639-1 code (e.g. th, id, ja) and local_language_name to "
        "the English name of the local language (e.g. Thai).\n"
        "Return valid JSON only."
    )


def _extract_json_object(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = [line for line in cleaned.splitlines() if not line.strip().startswith("```")]
        cleaned = "\n".join(lines).strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object found in phrase output")
    return cleaned[start : end + 1]


def _parse_phrase_output(text: str) -> PhraseLLMOutput:
    payload = json.loads(_extract_json_object(text))
    return PhraseLLMOutput.model_validate(payload)


def _block_lines(block: PhraseBlock, local_label: str, user_label: str, show_user: bool) -> list[str]:
    lines: list[str] = []
    if block.local_text:
        lines.append(f"{local_label}: {block.local_text}")
    if block.transliteration:
        lines.append(f"/{block.transliteration}/")
    if block.english_text:
        lines.append(f"English: {block.english_text}")
    if show_user and block.user_text:
        lines.append(f"{user_label}: {block.user_text}")
    return lines


def _render_phrase_text(result: PhraseResult) -> str:
    local_label = result.local_language_name or "Local"
    user_label = result.user_language_name or "User"
    show_user = result.user_language_code != "en"
    sections: list[str] = []
    for item in result.items:
        lines: list[str] = []
        if len(result.items) > 1 and item.original_name:
            lines.append(item.original_name)
        lines.extend(_block_lines(item, local_label, user_label, show_user))
        if lines:
            sections.append("\n".join(lines))
    if result.allergy_card:
        card = _block_lines(result.allergy_card, local_label, user_label, show_user)
        if card:
            card[0] = "⚠️ " + card[0]
            sections.append("\n".join(card))
    return "\n\n".join(sections)


def _is_invalid_key_error(exc: errors.APIError) -> bool:
    detail = str(exc).lower()
    return "api key" in detail or "api_key_invalid" in detail


async def _generate_via_gemini(prompt: str) -> str:
    if not settings.gemini_api_key:
        raise RuntimeError("gemini api key missing")
    response = await _client.aio.models.generate_content(
        model=settings.gemini_model,
        contents=[prompt],  # type: ignore[arg-type]
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=PhraseLLMOutput,
            temperature=0.3,
        ),
    )
    return response.text or ""


def _build_modelscope_messages(prompt: str) -> list[dict[str, Any]]:
    schema_json = json.dumps(PhraseLLMOutput.model_json_schema(), ensure_ascii=False)
    return [
        {
            "role": "system",
            "content": (
                prompt
                + "\n\nOutput ONLY a valid JSON object conforming to this JSON Schema "
                "(no markdown fences, no commentary):\n"
                + schema_json
            ),
        },
        {"role": "user", "content": "Generate the ordering phrases now."},
    ]


async def _generate_via_modelscope(prompt: str) -> str:
    if not settings.modelscope_api_key:
        raise RuntimeError("modelscope api key missing")
    return await _call_modelscope_chat(_build_modelscope_messages(prompt), settings.modelscope_model)


def _parse_phrase_result(text: str, user_code: str, user_name: str) -> PhraseResult | None:
    if not text:
        return None
    try:
        parsed = _parse_phrase_output(text)
    except Exception:
        logger.warning("phrase generation parse failed text=%s", text[:200])
        return None
    if not parsed.items:
        return None
    result = PhraseResult(
        **parsed.model_dump(),
        user_language_code=user_code,
        user_language_name=user_name,
    )
    result.phrase_text = _render_phrase_text(result)
    return result


def _phrase_backends() -> list[str]:
    """按服务器主后端排序；保留另一后端作为配额/限流时的兜底。"""
    if settings.vision_provider == "modelscope" and settings.modelscope_api_key:
        backends = ["modelscope", "gemini"]
    else:
        backends = ["gemini"]
        if settings.modelscope_api_key:
            backends.append("modelscope")
    return backends


async def generate_ordering_phrases(
    dish_names: list[str],
    allergens: str | None,
    user_lang: str = "zh",
    dish_translations: list[str] | None = None,
    destination_country: str | None = None,
) -> PhraseResult:
    """生成三语点餐话术与过敏提醒卡；主后端失败时自动切换另一后端。"""
    if not dish_names:
        return _failure("⚠️ 未识别到要点的菜，请重新选择菜品。")

    user_code = (user_lang or "zh").strip().lower()
    user_name = _LANGUAGE_NAMES.get(user_code, user_code.upper() or "English")
    prompt = _build_phrase_prompt(dish_names, allergens, user_code, dish_translations, destination_country)
    failure = _failure("⚠️ 话术生成失败，请稍后重试。")

    for backend in _phrase_backends():
        try:
            text = await (_generate_via_modelscope if backend == "modelscope" else _generate_via_gemini)(prompt)
        except errors.APIError as exc:
            logger.exception("phrase %s api error code=%s", backend, getattr(exc, "code", "?"))
            code = getattr(exc, "code", None)
            if code == 429:
                failure = _failure("⚠️ AI 服务当前繁忙，请 1 分钟后重试。")
            elif code == 400 and _is_invalid_key_error(exc):
                failure = _failure("⚠️ 话术生成服务配置异常，请联系管理员。")
            else:
                failure = _failure("⚠️ 话术生成失败，请稍后重试。")
            continue
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            logger.exception("phrase %s api error code=%s", backend, status)
            if status in (429, 503):
                failure = _failure("⚠️ AI 服务当前繁忙，请 1 分钟后重试。")
            elif status in (401, 403, 404):
                failure = _failure("⚠️ 话术生成服务配置异常，请联系管理员。")
            else:
                failure = _failure("⚠️ 话术生成失败，请稍后重试。")
            continue
        except Exception:
            logger.exception("phrase %s unexpected error", backend)
            failure = _failure("⚠️ 话术生成异常，请稍后重试。")
            continue

        result = _parse_phrase_result(text, user_code, user_name)
        if result:
            return result
        failure = _failure("⚠️ 未能生成话术，请稍后重试。")

    return failure
