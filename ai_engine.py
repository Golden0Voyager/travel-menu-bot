"""Gemini 3 多模态菜单分析。

使用 google-genai 新 SDK（async client）+ 图片压缩降低 token 成本。
"""
import io
import logging
import os
from enum import Enum

import httpx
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


class Allergen(str, Enum):
    """国际通用过敏原标签（参照 EU FIC Annex II / FDA Top 9）。

    在显示给用户的菜品行里渲染为 'Contains: Peanut, Shellfish' 等准确文字，
    避免用单 emoji 表达多义过敏原（🦐 既是虾也可能是甲壳类总称等）。
    """
    PEANUT = "Peanut"
    TREE_NUT = "Tree Nut"
    MILK = "Milk"
    EGG = "Egg"
    SOY = "Soy"
    WHEAT = "Wheat"
    FISH = "Fish"
    SHELLFISH = "Shellfish"
    MOLLUSK = "Mollusk"
    SESAME = "Sesame"
    SULFITE = "Sulfite"
    MUSTARD = "Mustard"
    CELERY = "Celery"
    LUPIN = "Lupin"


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
    allergens: list[Allergen] = Field(
        default_factory=list,
        description="International allergen labels triggered by this dish. "
                    "Use the canonical names from the Allergen enum (Peanut, Shellfish, ...). "
                    "Empty when none applies."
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


# ========== 全程陪餐：菜品照片 / 账单照片 schema ==========

class ImageType(str, Enum):
    """Discriminator for VisualReport sub-routing."""
    MENU = "menu"
    DISH = "dish"
    BILL = "bill"
    UNKNOWN = "unknown"


class DishReport(BaseModel):
    """端上来的单道菜照片分析结果。

    用户拍刚上的菜，告诉他：这是什么菜 / 食材有没有过敏原 / 看起来对不对 / 卫生提示。
    """
    original_name: str | None = Field(
        default=None,
        description="Dish name in original language if identifiable from appearance."
    )
    translated_name: str | None = Field(
        default=None,
        description="Translated dish name in target language."
    )
    looks_authentic: bool = Field(
        default=True,
        description="True if the dish looks like a typical version of itself."
    )
    visible_ingredients: list[str] = Field(
        default_factory=list,
        description="Ingredients clearly visible in the photo, in target language."
    )
    allergen_risks: list[Allergen] = Field(
        default_factory=list,
        description="Allergen labels (canonical enum) detected from visible ingredients."
    )
    portion_note: str | None = Field(
        default=None,
        description="Optional remark on portion size vs typical, in target language."
    )
    hygiene_caution: str | None = Field(
        default=None,
        description="Optional hygiene observation (e.g. undercooked, raw garnish), in target language."
    )
    overall_assessment: str = Field(
        description="One short sentence: what this dish is and whether to enjoy it, in target language."
    )


class BillItem(BaseModel):
    """账单上的一项明细。"""
    name: str | None = Field(
        default=None,
        description="Item name as printed; null if illegible."
    )
    price: str = Field(description="Item price as printed, e.g. '50K IDR'.")


class BillReport(BaseModel):
    """账单照片分析结果。

    解决"我有没有被多收？/ 要不要付小费？"两个最常见焦虑。
    """
    items: list[BillItem] = Field(default_factory=list)
    subtotal: str | None = Field(default=None, description="Pre-tax pre-service subtotal if present.")
    service_charge: str | None = Field(
        default=None,
        description="Service charge line if present, e.g. '6.5K IDR (10%)'."
    )
    tax: str | None = Field(
        default=None,
        description="Tax line if present, e.g. '7.15K IDR (11%)'."
    )
    total: str = Field(description="Grand total as printed on the bill.")
    total_converted: str | None = Field(
        default=None,
        description="Total converted to user's home currency, e.g. '38 CNY'."
    )
    tipping_advice: str = Field(
        description="One short sentence on local tipping etiquette in target language."
    )
    anomaly_warnings: list[str] = Field(
        default_factory=list,
        description="Specific anomalies in target language, e.g. duplicate items, overcharge vs menu."
    )


class VisualReport(BaseModel):
    """统一图片分析报告。AI 根据图片内容选择 image_type，填对应子报告。"""
    image_type: ImageType
    menu_report: MenuReport | None = None
    dish_report: DishReport | None = None
    bill_report: BillReport | None = None
    routing_note: str | None = Field(
        default=None,
        description="User-facing hint in target language when image_type=unknown."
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

_RETRYABLE_GEMINI_STATUS_CODES = {404, 429, 500, 502, 503, 504}
_NON_RETRYABLE_GEMINI_REASONS = {"API_KEY_INVALID"}


def _gemini_error_reasons(exc: Exception) -> set[str]:
    reasons: set[str] = set()
    status = getattr(exc, "status", None)
    if isinstance(status, str):
        reasons.add(status)

    payload = getattr(exc, "details", None)
    if not isinstance(payload, dict):
        return reasons
    error = payload.get("error", payload)
    if not isinstance(error, dict):
        return reasons

    reason = error.get("reason")
    if isinstance(reason, str):
        reasons.add(reason)
    for detail in error.get("details", []):
        if isinstance(detail, dict) and isinstance(detail.get("reason"), str):
            reasons.add(detail["reason"])
    return reasons


def _is_retryable_gemini_error(exc: Exception) -> bool:
    if _gemini_error_reasons(exc) & _NON_RETRYABLE_GEMINI_REASONS:
        return False
    if isinstance(exc, (TimeoutError, httpx.TimeoutException)):
        return True
    return getattr(exc, "code", None) in _RETRYABLE_GEMINI_STATUS_CODES


async def _generate_content_with_fallback(
    *,
    contents: list,
    config: types.GenerateContentConfig,
):
    models = settings.gemini_models
    for attempt, model in enumerate(models):
        try:
            response = await _client.aio.models.generate_content(
                model=model,
                contents=contents,
                config=config,
            )
            if attempt:
                logger.info(
                    "gemini fallback succeeded model=%s failed_attempts=%d",
                    model,
                    attempt,
                )
            return response
        except Exception as exc:
            if not _is_retryable_gemini_error(exc):
                raise
            if attempt == len(models) - 1:
                raise
            logger.warning(
                "gemini model failed; trying fallback model=%s next_model=%s "
                "code=%s error_type=%s",
                model,
                models[attempt + 1],
                getattr(exc, "code", None),
                type(exc).__name__,
            )
    raise RuntimeError("Gemini model chain is empty")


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
            f"\nFor price_converted: convert any visible price to {home_currency} "
            f"using rate 1 IDR = {exchange_rate:.6f} {home_currency}. "
            f"Format as e.g. '23 {home_currency}'."
        )

    grounding_block = ""
    if grounding_context:
        grounding_block = (
            "\n\n=== VERIFIED RECIPE DATABASE (authoritative — use these facts) ===\n"
            f"{grounding_context}\n"
            "=== END DATABASE ===\n"
            "When a dish on the menu matches one in the database above, TRUST the database "
            "ingredients and allergen labels over your general knowledge.\n"
        )

    return (
        "Role: You are a world-class Michelin Chef and Clinical Dietitian specializing "
        "in international travel food safety, especially Southeast Asian cuisine.\n"
        f"{grounding_block}\n"
        "Task: Analyze the menu image and return a JSON object conforming to MenuReport schema.\n\n"
        "Per-dish field guidance:\n"
        "- seq: sequential 1, 2, 3... in the order they appear on the menu\n"
        "- original_number: if the menu has a printed number/code for this dish "
        "(e.g. '5', 'A12', 'B-3'), include the number. Omit entirely if not numbered.\n"
        "- original_name: ALWAYS preserve the dish name in its original language. "
        "Do NOT translate this field.\n"
        f"- translated_name: translate the dish name into language code: {target_lang}.\n"
        f"- safety: classify against user's allergens [{allergens}]:\n"
        "    * 'safe' = no conflict\n"
        "    * 'caution' = MAY contain a hidden allergen (e.g. shrimp paste in Thai curry, "
        "hidden dairy, fish sauce, nut oils — not visible but typical for this cuisine)\n"
        "    * 'unsafe' = CONFIRMED contains a listed allergen\n"
        "- safety_reason: required when caution/unsafe. One short phrase like '含花生酱' "
        f"in {target_lang}. Empty/null when safe.\n"
        "- attributes: zero or more of Vegan / Vegetarian / Halal / Kosher / GF / DF / NF. "
        "Only include when clearly applicable from the dish composition.\n"
        "- allergens: list of canonical allergen labels actually present (or likely present) "
        "in this dish. Choose from this fixed vocabulary (international convention, "
        "EU FIC Annex II / FDA Top 9): Peanut, Tree Nut, Milk, Egg, Soy, Wheat, Fish, "
        "Shellfish, Mollusk, Sesame, Sulfite, Mustard, Celery, Lupin. "
        "Empty list when none applies. This is independent of the user's allergen list — "
        "list everything the dish contains, the renderer will surface them as 'Contains: ...'.\n"
        "- spice_level: 0 (none) / 1 (mild) / 2 (medium) / 3 (hot). Inferred from "
        "cuisine norms even if menu doesn't say.\n"
        "- price_original: as-is from menu when visible, e.g. '50K IDR'.\n"
        f"{price_instruction}\n"
        "- is_top_pick: true for dishes you would actively recommend "
        "(safest + most tourist-friendly + reasonable price). Cap: at most 3 picks. "
        "**Adaptive rules (HARD constraint)**: "
        "if the menu has only 1 dish, set is_top_pick=false for it (no point picking "
        "the only option — leave it to the user). "
        "If the menu has 2-3 dishes, mark at most 1 dish as top_pick — only when it is "
        "clearly outstanding versus the others; otherwise mark none. "
        "If the menu has 4+ dishes, mark up to 3 top picks.\n\n"
        "top3_reasons: parallel list of reasons for the top_pick dishes (must match the "
        "count of dishes with is_top_pick=true). Each entry references a top_pick dish "
        f"by seq with a single-line reason in {target_lang}. "
        "Leave empty list ([]) when there are no top picks (1-dish menu or no standout).\n\n"
        "risk_summary: one short sentence in target language summarizing total risk "
        f"(e.g. '今日检测到 2 道含花生、1 道含虾的菜品'). Use target_lang={target_lang}.\n\n"
        "cultural_note: optional one-line cultural framing of the entire menu in target language. "
        "Leave null when nothing notable.\n\n"
        "If the menu is too large, only analyze the top 10 dishes (cover the most prominent / "
        "most likely ordered)."
    )


async def analyze_menu_with_allergens(
    image_bytes: bytes,
    allergens: str,
    target_lang: str = "zh",
    home_currency: str | None = None,
    exchange_rate: float | None = None,
    grounding_context: str | None = None,
) -> MenuReport | str:
    """分析菜单图片，返回结构化 MenuReport 对象。

    失败路径返回 str（面向用户的友好提示），调用方据 isinstance 区分。
    """
    try:
        compressed = _compress_image(image_bytes)
    except Exception:
        logger.exception("image preprocess failed")
        return "⚠️ 图片格式无法识别，请重新拍摄一张清晰的菜单照片。"

    try:
        response = await _generate_content_with_fallback(
            contents=[
                "请分析这份菜单图片。",
                types.Part.from_bytes(data=compressed, mime_type="image/jpeg"),
            ],
            config=types.GenerateContentConfig(
                system_instruction=_build_system_prompt(
                    allergens, target_lang, home_currency, exchange_rate, grounding_context,
                ),
                response_mime_type="application/json",
                response_schema=MenuReport,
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

    try:
        return MenuReport.model_validate_json(text)
    except Exception:
        logger.exception("gemini returned malformed json: %s", text[:500])
        return "⚠️ AI 输出格式异常，请稍后重试。"


def _build_visual_prompt(
    allergens: str,
    target_lang: str,
    home_currency: str | None = None,
    exchange_rate: float | None = None,
    grounding_context: str | None = None,
    destination_country: str | None = None,
    phone_country_hint: str | None = None,
    disliked_ingredients: str | None = None,
    liked_flavors: str | None = None,
) -> str:
    """全程陪餐统一提示词：先判别图片类型，再填对应子报告。

    复用 menu 现有提示词作为 image_type=menu 的子规则，新增 dish/bill 子规则。
    location hints 用于 tipping_advice / cuisine context（仅当至少一个信号存在时插入）。
    User preferences（likes/dislikes）作为软约束注入：不剔除，只影响排序。
    """
    menu_block = _build_system_prompt(
        allergens, target_lang, home_currency, exchange_rate, grounding_context,
    )

    location_block = ""
    if destination_country or phone_country_hint:
        dest_line = destination_country or "(not set)"
        phone_line = phone_country_hint or "(unknown)"
        location_block = (
            "\n=== Location hints (use in order of precedence — trust the bill image first) ===\n"
            "1. Bill / menu image content (currency, language, restaurant name) — HIGHEST priority.\n"
            f"2. User-set destination: {dest_line}\n"
            f"3. Phone country code (fallback): {phone_line}\n"
            "If signals conflict, trust the image (user is physically there). "
            "Use this hint to calibrate tipping_advice on bills and to flavor cuisine context.\n"
            "=== End location hints ===\n"
        )

    preference_block = ""
    if disliked_ingredients or liked_flavors:
        dislike_line = disliked_ingredients or "(none)"
        like_line = liked_flavors or "(none)"
        preference_block = (
            "\n=== User preferences (SOFT constraints — affect ranking only, never exclusion) ===\n"
            f"- Disliked ingredients: {dislike_line}\n"
            "  When a dish visibly contains one of these, deprioritize it from top_pick "
            "(do NOT drop it from the dish list — user may still want to know it exists). "
            "Optionally note the dislike in safety_reason or cultural_note when relevant.\n"
            f"- Liked flavors / ingredients: {like_line}\n"
            "  When a dish matches a liked flavor, bias toward including it in top_pick "
            "and mentioning the match in its top3_reasons reason.\n"
            "Note: allergens above are a HARD constraint (safety: unsafe / caution); "
            "preferences here are SOFT (ranking only).\n"
            "=== End user preferences ===\n"
        )

    price_convert_for_bill = ""
    if home_currency and exchange_rate:
        price_convert_for_bill = (
            f"\n  Also fill bill_report.total_converted as the grand total in "
            f"{home_currency} using rate 1 IDR = {exchange_rate:.6f} {home_currency}, "
            f"e.g. '38 {home_currency}'."
        )

    return (
        "Role: You are a Michelin chef + clinical dietitian + travel concierge specializing in "
        "Southeast Asian cuisine. The user sent a photo from somewhere along their dining journey.\n"
        f"{location_block}"
        f"{preference_block}\n"
        "Task: First, classify the photo into one of four types, then fill ONLY the matching "
        "sub-report:\n\n"
        "1. image_type='menu' — printed/written menu with multiple dishes listed.\n"
        "   Fill menu_report following these per-dish rules:\n"
        f"{menu_block}\n"
        "   Leave dish_report, bill_report, routing_note as null.\n\n"
        "2. image_type='dish' — a single served plate of food (the user has received the dish).\n"
        "   Fill dish_report:\n"
        f"   - original_name: dish name in its native language if recognizable, else null.\n"
        f"   - translated_name: name in {target_lang}, else null.\n"
        "   - looks_authentic: true unless something looks visibly wrong (e.g. wrong color, "
        "missing key component, overly modified version).\n"
        f"   - visible_ingredients: list 3-8 ingredients clearly visible, written in {target_lang}.\n"
        "   - allergen_risks: list of canonical allergen labels (Peanut, Tree Nut, Milk, Egg, Soy, "
        "Wheat, Fish, Shellfish, Mollusk, Sesame, Sulfite, Mustard, Celery, Lupin) you can confirm "
        "or strongly suspect from the appearance. Independent of user allergens.\n"
        f"   - portion_note: optional one-line remark in {target_lang} if portion looks unusual.\n"
        f"   - hygiene_caution: optional one-line caution in {target_lang} if you see anything "
        "concerning (undercooked, raw garnish in unsafe-water region, etc).\n"
        f"   - overall_assessment: one short sentence in {target_lang}: what the dish is and "
        f"whether it's safe given user's allergens [{allergens}].\n"
        "   Leave menu_report, bill_report, routing_note as null.\n\n"
        "3. image_type='bill' — restaurant bill / receipt.\n"
        "   Fill bill_report:\n"
        "   - items: list of BillItem; if a line is illegible, set name=null and price='?'.\n"
        "   - subtotal / service_charge / tax: extract if printed, else null.\n"
        "   - total: grand total as printed.\n"
        f"   - total_converted: total in {home_currency or 'home currency'} (skip if no rate)."
        f"{price_convert_for_bill}\n"
        f"   - tipping_advice: one short sentence in {target_lang} on local tipping custom. "
        "Mention if service is already included (no extra tip needed). "
        "Calibrate to the country inferred via the location hints above.\n"
        f"   - anomaly_warnings: list anything suspicious in {target_lang} (duplicate items, "
        "math doesn't add up, line item far above local norm). Empty list when fine.\n"
        "   Leave menu_report, dish_report, routing_note as null.\n\n"
        "4. image_type='unknown' — photo is not recognizably a menu, dish, or bill "
        "(e.g. landscape, screenshot, unrelated object).\n"
        f"   Fill ONLY routing_note: one short sentence in {target_lang} kindly asking the user "
        f"to send a menu / dish / bill photo. Leave all sub-reports null.\n\n"
        "Output: a single JSON object conforming to VisualReport schema."
    )


async def analyze_visual(
    image_bytes: bytes,
    allergens: str,
    target_lang: str = "zh",
    home_currency: str | None = None,
    exchange_rate: float | None = None,
    grounding_context: str | None = None,
    destination_country: str | None = None,
    phone_country_hint: str | None = None,
    disliked_ingredients: str | None = None,
    liked_flavors: str | None = None,
) -> VisualReport | str:
    """统一图片入口：自动判别 menu / dish / bill / unknown，填对应子报告。

    location 三层信号（bill OCR > destination_country > phone_country_hint）+
    用户偏好（disliked_ingredients / liked_flavors 软约束）通过 _build_visual_prompt
    注入到 system prompt 顶部。

    失败路径返回 str（面向用户的友好提示），调用方据 isinstance 区分。
    """
    try:
        compressed = _compress_image(image_bytes)
    except Exception:
        logger.exception("image preprocess failed")
        return "⚠️ 图片格式无法识别，请重新拍摄一张清晰的照片。"

    try:
        response = await _generate_content_with_fallback(
            contents=[
                "请分析这张图片。",
                types.Part.from_bytes(data=compressed, mime_type="image/jpeg"),
            ],
            config=types.GenerateContentConfig(
                system_instruction=_build_visual_prompt(
                    allergens, target_lang, home_currency, exchange_rate, grounding_context,
                    destination_country=destination_country,
                    phone_country_hint=phone_country_hint,
                    disliked_ingredients=disliked_ingredients,
                    liked_flavors=liked_flavors,
                ),
                response_mime_type="application/json",
                response_schema=VisualReport,
            ),
        )
    except errors.APIError as e:
        logger.exception("gemini visual api error code=%s message=%s",
                         getattr(e, "code", "?"), str(e))
        code = getattr(e, "code", None)
        if code == 429:
            return "⚠️ AI 服务当前繁忙，请 1 分钟后重试。"
        if code == 404:
            return "⚠️ AI 模型配置错误，请联系开发者。"
        if code == 400:
            return "⚠️ 图片无法识别，请确认照片清晰可读。"
        return "⚠️ AI 解析失败，请稍后重试。"
    except Exception:
        logger.exception("gemini visual unexpected error")
        return "⚠️ AI 解析异常，请稍后重试。"

    text = response.text
    if not text:
        logger.warning("gemini visual empty text, candidates=%s", response.candidates)
        return "⚠️ AI 未能识别图片内容，请换一张更清晰的照片。"

    try:
        return VisualReport.model_validate_json(text)
    except Exception:
        logger.exception("gemini visual malformed json: %s", text[:500])
        return "⚠️ AI 输出格式异常，请稍后重试。"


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
    result = asyncio.run(analyze_menu_with_allergens(img, allergens))
    if isinstance(result, str):
        print(result)
    else:
        print(result.model_dump_json(indent=2))
