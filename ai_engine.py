"""Gemini 3 多模态菜单分析。

使用 google-genai 新 SDK（async client）+ 图片压缩降低 token 成本。
"""
import io
import logging
import os
from enum import Enum

from google import genai
from google.genai import errors, types
from PIL import Image
from pydantic import BaseModel, Field

from config import settings

logger = logging.getLogger(__name__)


class DishSafety(str, Enum):
    SAFE = "safe"
    CAUTION = "caution"
    UNSAFE = "unsafe"


class DishAttribute(str, Enum):
    VEGAN = "Vegan"
    VEGETARIAN = "Vegetarian"
    HALAL = "Halal"
    KOSHER = "Kosher"
    GLUTEN_FREE = "GF"
    DAIRY_FREE = "DF"
    NUT_FREE = "NF"


class Dish(BaseModel):
    seq: int = Field(description="List sequence starting from 1")
    original_number: str | None = Field(
        default=None,
        description="Number printed on the menu, e.g. '5' or 'A12'. Omit if menu has no numbering for this dish."
    )
    original_name: str = Field(description="Dish name in original language, always preserved")
    translated_name: str = Field(description="Translated dish name in target language")
    safety: DishSafety
    safety_reason: str | None = Field(
        default=None,
        description="If caution/unsafe, the offending or potentially offending ingredient(s)"
    )
    attributes: list[DishAttribute] = Field(default_factory=list)
    allergen_emojis: str = Field(
        default="",
        description="Concatenated allergen emojis: 🥜🦐🥛🌾🐟🥚🦀 (repeat for emphasis)"
    )
    spice_level: int = Field(default=0, ge=0, le=3, description="0 none, 1 mild, 2 medium, 3 hot")
    price_original: str | None = Field(default=None, description="e.g. '50K IDR'")
    price_converted: str | None = Field(
        default=None,
        description="e.g. '23 CNY', shown only when home currency != IDR"
    )
    is_top_pick: bool = False


class TopPickReason(BaseModel):
    seq: int = Field(description="Refers to Dish.seq in the same MenuReport")
    reason: str = Field(description="One-line reason why this dish is recommended")


class MenuReport(BaseModel):
    risk_summary: str = Field(description="One-line risk overview for the user's allergens")
    dishes: list[Dish]
    top3_reasons: list[TopPickReason] = Field(default_factory=list)
    cultural_note: str | None = Field(
        default=None,
        description="Optional one-line cultural context for the whole menu"
    )


def _build_http_options() -> types.HttpOptions | None:
    """若环境里配了 HTTPS_PROXY / ALL_PROXY（大陆常见），同时把它传给 sync + async httpx client。

    google-genai 的 async httpx client 不默认读 trust_env，必须显式注入 proxy。
    """
    proxy = (
        os.environ.get("HTTPS_PROXY")
        or os.environ.get("https_proxy")
        or os.environ.get("ALL_PROXY")
        or os.environ.get("all_proxy")
    )
    if not proxy:
        return None
    logger.info("genai client using proxy: %s", proxy.split("@")[-1])  # 隐藏可能的 user:pass
    return types.HttpOptions(
        client_args={"proxy": proxy},
        async_client_args={"proxy": proxy},
    )


_client = genai.Client(api_key=settings.gemini_api_key, http_options=_build_http_options())

_MAX_IMAGE_DIM = 1024  # 最长边像素，超过则等比缩放
_JPEG_QUALITY = 85


def _compress_image(image_bytes: bytes) -> bytes:
    """等比压缩到最长边 <=1024，转 JPEG 降低 token 消耗。"""
    img = Image.open(io.BytesIO(image_bytes))
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    w, h = img.size
    longest = max(w, h)
    if longest > _MAX_IMAGE_DIM:
        scale = _MAX_IMAGE_DIM / longest
        img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=_JPEG_QUALITY, optimize=True)
    out = buf.getvalue()
    logger.debug("image compressed: %d -> %d bytes (%dx%d)", len(image_bytes), len(out), *img.size)
    return out


def _build_system_prompt(
    allergens: str,
    target_lang: str,
    home_currency: str | None = None,
    exchange_rate: float | None = None,
    grounding_context: str | None = None,
) -> str:
    price_instruction = ""
    if home_currency and exchange_rate:
        price_instruction = (
            f"\n6. If prices are visible in the menu, append a conversion to {home_currency} "
            f"using rate: 1 IDR = {exchange_rate:.6f} {home_currency}. "
            f"Format: original price (≈ converted_amount {home_currency})."
        )

    grounding_block = ""
    if grounding_context:
        grounding_block = (
            "\n\n=== VERIFIED RECIPE DATABASE (authoritative — use these facts) ===\n"
            f"{grounding_context}\n"
            "=== END DATABASE ===\n"
            "When a dish in the menu matches one in the database above, TRUST the database "
            "ingredients and allergen labels over your general knowledge.\n"
        )

    return (
        "Role: You are a world-class Michelin Chef and Clinical Dietitian specializing "
        "in international travel food safety, especially Southeast Asian cuisine.\n"
        f"{grounding_block}\n"
        "Task:\n"
        "1. OCR & Transcribe every dish name and description in the menu image.\n"
        f"2. Translate all identified content into language code: {target_lang}.\n"
        "3. Infer hidden ingredients from culinary knowledge (e.g., shrimp paste in Thai curry, "
        "hidden dairy, fish sauce, nut oils).\n"
        f"4. Cross-check inferred ingredients against the user's allergen list: [{allergens}].\n"
        "5. For each dish, explicitly mark it '✅ Safe' or '⚠️ UNSAFE' plus the offending ingredient."
        f"{price_instruction}\n"
        "7. At the END, add a *🏆 TOP 3 推荐 / TOP 3 Recommended* section listing the 3 dishes "
        "that best balance: (a) safe for the user's allergens, (b) tourist-friendly flavor, "
        "(c) reasonable price. For each, give 1 line: name | ✅/⚠️ safety | why recommend.\n\n"
        "WhatsApp Formatting Rules:\n"
        "- Use *bold text* for titles and warnings (e.g., *⚠️ ALLERGY WARNING*).\n"
        "- Use _italic_ for cultural background or short descriptions.\n"
        "- DO NOT use markdown headers (# or ##).\n"
        "- Put a top-level risk summary at the very beginning.\n"
        "- Keep total length under 1500 characters. If the menu is too large, only analyze the top 10 dishes."
    )


async def analyze_menu_with_allergens(
    image_bytes: bytes,
    allergens: str,
    target_lang: str = "zh",
    home_currency: str | None = None,
    exchange_rate: float | None = None,
    grounding_context: str | None = None,
) -> str:
    """分析菜单图片并返回 WhatsApp 友好的结构化报告。

    单次 one-pass 推理。失败时返回面向用户的友好提示（不抛异常），
    让调用方直接转发给用户。
    """
    try:
        compressed = _compress_image(image_bytes)
    except Exception:
        logger.exception("image preprocess failed")
        return "⚠️ 图片格式无法识别，请重新拍摄一张清晰的菜单照片。"

    try:
        response = await _client.aio.models.generate_content(
            model=settings.gemini_model,
            contents=[
                "请分析这份菜单图片。",
                types.Part.from_bytes(data=compressed, mime_type="image/jpeg"),
            ],
            config=types.GenerateContentConfig(
                system_instruction=_build_system_prompt(
                    allergens, target_lang, home_currency, exchange_rate, grounding_context,
                ),
                temperature=0.3,
            ),
        )
    except errors.APIError as e:
        logger.exception("gemini api error code=%s message=%s", getattr(e, "code", "?"), str(e))
        code = getattr(e, "code", None)
        if code == 429:
            return "⚠️ AI 服务当前繁忙，请 1 分钟后重试。"
        if code == 404:
            return "⚠️ AI 模型配置错误，请联系开发者。"
        if code == 400:
            return "⚠️ 图片无法识别，请确认菜单清晰可读。"
        return "⚠️ AI 解析失败，请稍后重试。"
    except Exception:
        logger.exception("gemini unexpected error")
        return "⚠️ AI 解析异常，请稍后重试。"

    text = response.text
    if not text:
        logger.warning("gemini returned empty text, candidates=%s", response.candidates)
        return "⚠️ AI 未能识别菜单内容，请换一张更清晰的照片。"
    return text


if __name__ == "__main__":
    import asyncio
    import sys
    from logging_conf import setup_logging

    setup_logging(settings.log_level)
    if len(sys.argv) < 2:
        print(f"用法: python ai_engine.py <image_path> [allergens]")
        print(f"model = {settings.gemini_model}")
        sys.exit(0)

    path = sys.argv[1]
    allergens = sys.argv[2] if len(sys.argv) > 2 else "peanut, shrimp"
    with open(path, "rb") as f:
        img = f.read()
    print(asyncio.run(analyze_menu_with_allergens(img, allergens)))
