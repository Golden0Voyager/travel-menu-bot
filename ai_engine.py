"""Gemini 3 多模态菜单分析。

使用 google-genai 新 SDK（async client）+ 图片压缩降低 token 成本。
"""
import io
import logging

from google import genai
from google.genai import errors, types
from PIL import Image

from config import settings

logger = logging.getLogger(__name__)

_client = genai.Client(api_key=settings.gemini_api_key)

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


def _build_system_prompt(allergens: str, target_lang: str) -> str:
    return (
        "Role: You are a world-class Michelin Chef and Clinical Dietitian specializing "
        "in international travel food safety.\n"
        "Task:\n"
        "1. OCR & Transcribe every dish name and description in the menu image.\n"
        f"2. Translate all identified content into language code: {target_lang}.\n"
        "3. Infer hidden ingredients from culinary knowledge (e.g., shrimp paste in Thai curry, "
        "hidden dairy, fish sauce, nut oils).\n"
        f"4. Cross-check inferred ingredients against the user's allergen list: [{allergens}].\n"
        "5. For each dish, explicitly mark it '✅ Safe' or '⚠️ UNSAFE' plus the offending ingredient.\n\n"
        "WhatsApp Formatting Rules:\n"
        "- Use *bold text* for titles and warnings (e.g., *⚠️ ALLERGY WARNING*).\n"
        "- Use _italic_ for cultural background or short descriptions.\n"
        "- DO NOT use markdown headers (# or ##).\n"
        "- Put a top-level risk summary at the very beginning.\n"
        "- Keep total length under 1500 characters if possible."
    )


async def analyze_menu_with_allergens(
    image_bytes: bytes,
    allergens: str,
    target_lang: str = "zh",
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
                system_instruction=_build_system_prompt(allergens, target_lang),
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
