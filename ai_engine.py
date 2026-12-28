"""Gemini 3 多模态菜单分析。

使用 google-genai 新 SDK（async client）+ 图片压缩降低 token 成本。
"""

import asyncio
import base64
import io
import json
import logging
import os
import time
from enum import StrEnum
from typing import Any

import httpx
from google import genai
from google.genai import errors, types
from PIL import Image
from pydantic import BaseModel, Field

from config import settings

logger = logging.getLogger(__name__)


class DishSafety(StrEnum):
    SAFE = "safe"
    CAUTION = "caution"
    UNSAFE = "unsafe"


class DishAttribute(StrEnum):
    VEGAN = "Vegan"
    VEGETARIAN = "Vegetarian"
    HALAL = "Halal"
    KOSHER = "Kosher"
    GLUTEN_FREE = "GF"
    DAIRY_FREE = "DF"
    NUT_FREE = "NF"


class Allergen(StrEnum):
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
        description="Number printed on the menu, e.g. '5' or 'A12'. Omit if menu has no numbering for this dish.",
    )
    original_name: str = Field(description="Dish name in original language, always preserved")
    translated_name: str = Field(description="Translated dish name in target language")
    safety: DishSafety
    safety_reason: str | None = Field(
        default=None, description="If caution/unsafe, the offending or potentially offending ingredient(s)"
    )
    attributes: list[DishAttribute] = Field(default_factory=list)
    allergens: list[Allergen] = Field(
        default_factory=list,
        description="International allergen labels triggered by this dish. "
        "Use the canonical names from the Allergen enum (Peanut, Shellfish, ...). "
        "Empty when none applies.",
    )
    spice_level: int = Field(default=0, ge=0, le=3, description="0 none, 1 mild, 2 medium, 3 hot")
    price_original: str | None = Field(default=None, description="e.g. '50K IDR'")
    price_converted: str | None = Field(default=None, description="e.g. '23 CNY', shown only when home currency != IDR")
    is_top_pick: bool = False


class TopPickReason(BaseModel):
    seq: int = Field(description="Refers to Dish.seq in the same MenuReport")
    reason: str = Field(description="One-line reason why this dish is recommended")


class MenuReport(BaseModel):
    risk_summary: str = Field(description="One-line risk overview for the user's allergens")
    dishes: list[Dish]
    top3_reasons: list[TopPickReason] = Field(default_factory=list)
    cultural_note: str | None = Field(default=None, description="Optional one-line cultural context for the whole menu")


# ========== 全程陪餐：菜品照片 / 账单照片 schema ==========


class ImageType(StrEnum):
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
        default=None, description="Dish name in original language if identifiable from appearance."
    )
    translated_name: str | None = Field(default=None, description="Translated dish name in target language.")
    looks_authentic: bool = Field(default=True, description="True if the dish looks like a typical version of itself.")
    visible_ingredients: list[str] = Field(
        default_factory=list, description="Ingredients clearly visible in the photo, in target language."
    )
    allergen_risks: list[Allergen] = Field(
        default_factory=list, description="Allergen labels (canonical enum) detected from visible ingredients."
    )
    portion_note: str | None = Field(
        default=None, description="Optional remark on portion size vs typical, in target language."
    )
    hygiene_caution: str | None = Field(
        default=None, description="Optional hygiene observation (e.g. undercooked, raw garnish), in target language."
    )
    overall_assessment: str = Field(
        description="One short sentence: what this dish is and whether to enjoy it, in target language."
    )


class BillItem(BaseModel):
    """账单上的一项明细。"""

    name: str | None = Field(default=None, description="Item name as printed; null if illegible.")
    price: str = Field(description="Item price as printed, e.g. '50K IDR'.")


class BillReport(BaseModel):
    """账单照片分析结果。

    解决"我有没有被多收？/ 要不要付小费？"两个最常见焦虑。
    """

    items: list[BillItem] = Field(default_factory=list)
    subtotal: str | None = Field(default=None, description="Pre-tax pre-service subtotal if present.")
    service_charge: str | None = Field(
        default=None, description="Service charge line if present, e.g. '6.5K IDR (10%)'."
    )
    tax: str | None = Field(default=None, description="Tax line if present, e.g. '7.15K IDR (11%)'.")
    total: str = Field(description="Grand total as printed on the bill.")
    total_converted: str | None = Field(
        default=None, description="Total converted to user's home currency, e.g. '38 CNY'."
    )
    tipping_advice: str = Field(description="One short sentence on local tipping etiquette in target language.")
    anomaly_warnings: list[str] = Field(
        default_factory=list,
        description="Specific anomalies in target language, e.g. duplicate items, overcharge vs menu.",
    )


class VisualReport(BaseModel):
    """统一图片分析报告。AI 根据图片内容选择 image_type，填对应子报告。"""

    image_type: ImageType
    menu_report: MenuReport | None = None
    dish_report: DishReport | None = None
    bill_report: BillReport | None = None
    routing_note: str | None = Field(
        default=None, description="User-facing hint in target language when image_type=unknown."
    )


def _build_http_options() -> types.HttpOptions | None:
    """若环境里配了 HTTPS_PROXY / ALL_PROXY（大陆常见），同时把它传给 sync + async httpx client。

    google-genai 的 async httpx client 不默认读 trust_env，必须显式注入 proxy。
    """
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or os.environ.get("ALL_PROXY")
    if not proxy:
        return None
    logger.info("genai client using proxy: %s", proxy.split("@")[-1])  # 隐藏可能的 user:pass
    return types.HttpOptions(
        client_args={"proxy": proxy},
        async_client_args={"proxy": proxy},
    )


_client = genai.Client(
    api_key=settings.gemini_api_key or "unconfigured-gemini-key",
    http_options=_build_http_options(),
)

_MAX_IMAGE_DIM = 2400  # 最长边像素，超过则等比缩放
_JPEG_QUALITY = 85
# 按模型真实上限设置 max_tokens（不用保守 16384，也不盲目一律 262144 导致 400 溢出）：
# - DeepSeek-V4.1 / Qwen4 / Qwen3.5：官方支持 262144 输出上限（已实测 1017 与 Qwen4-35B-A3B 兼容 262144）
# - Qwen3.8 系列：服务端明确范围 [1, 131072]
# - 未列名模型：回退 32768，避免 input + max_tokens 超出模型总上下文
_MODELSCOPE_MAX_TOKENS = 262144
_QWEN38_MAX_TOKENS = 131072
_MODELSCOPE_SAFE_DEFAULT_MAX_TOKENS = 32768


def _modelscope_max_tokens(model: str) -> int:
    """按模型真实输出/上下文上限返回 max_tokens。"""
    if "Qwen3.8" in model:
        return _QWEN38_MAX_TOKENS
    if "DeepSeek-V4.1" in model or "Qwen4" in model or "Qwen3.5" in model:
        return _MODELSCOPE_MAX_TOKENS
    return _MODELSCOPE_SAFE_DEFAULT_MAX_TOKENS


def _compress_image(image_bytes: bytes, max_dim: int | None = None) -> bytes:
    """等比压缩到最长边 <=max_dim（缺省 _MAX_IMAGE_DIM），转 JPEG 降低 token 消耗。"""
    cap = max_dim if max_dim is not None else _MAX_IMAGE_DIM
    img: Image.Image = Image.open(io.BytesIO(image_bytes))
    w, h = img.size
    longest = max(w, h)
    if img.format == "JPEG" and longest <= cap:
        return image_bytes
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    if longest > cap:
        scale = cap / longest
        img = img.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=_JPEG_QUALITY, optimize=True)
    out = buf.getvalue()
    logger.debug("image compressed: %d -> %d bytes (%dx%d)", len(image_bytes), len(out), *img.size)
    return out


# ========== ModelScope（OpenAI 兼容）可选后端 ==========

def _resolve_vision_backend(model: str | None, provider: str | None = None) -> str:
    """解析视觉后端：modelscope | sensenova | gemini。

    显式 provider 优先；其次商汤模型前缀（sensenova-）；含 '/' 的模型名视为 ModelScope；再回退服务器配置。
    """
    if provider in ("modelscope", "sensenova", "gemini"):
        return provider
    if model:
        if model.startswith("sensenova-"):
            return "sensenova"
        if "/" in model:
            return "modelscope"
    if settings.vision_provider in ("modelscope", "sensenova"):
        return settings.vision_provider
    return "gemini"


def _use_modelscope(model: str | None, provider: str | None = None) -> bool:
    """provider 显式指定时优先（含调试开关）；其次看模型名/服务器配置。

    含 '/' 的模型名视为 ModelScope 模型 ID（如 Qwen/Qwen4-35B-A3B）。
    """
    return _resolve_vision_backend(model, provider) == "modelscope"


_ALLERGEN_CHECK_SUFFIX = (
    "\n\n【强制过敏原排查】不要省略推断：逐道菜先列出可见食材与泰式/东南亚常见隐藏调料"
    "（鱼露 nam pla、虾酱 kapi、虾米、花生、鸡蛋、小麦酱油、椰浆等），再将用户过敏原列表中的每一项"
    "与它们对照，把命中的过敏原全部填入 allergens（不要只填最明显的一种；甲壳类请用 Shellfish 标签，"
    "不要写成 Mollusk）。即使使用非思考模式也必须完整填写 allergens 与 safety_reason。"
)


_LIGHT_THINKING_SUFFIX = (
    "\n\n【轻思考效率要求】请精炼思考，内部分析控制在 200 字左右，不要反复自我推演；"
    "但必须先对照一遍用户过敏原列表确认无遗漏，随后直接输出完整 JSON。"
)


def _resolve_thinking_mode(thinking: str | None = None) -> str:
    """归一化思考档位：off（关思考）| light（轻思考）| on（标准思考）；未指定时读服务器配置。"""
    if thinking in ("off", "light", "on"):
        return thinking
    return "on" if settings.modelscope_enable_thinking else "off"


_MULTI_PAGE_USER_PROMPT = (
    "These {count} images are pages or overlapping sections of ONE menu. Read ALL of them and merge "
    "into ONE complete menu report: combine all dishes in page order, keep each dish's printed number "
    "in original_number, deduplicate dishes repeated across overlapping photos/pages, and do not omit "
    "dishes from any page."
)


def _openai_image_content(text: str, images: list[bytes]) -> list[dict[str, Any]]:
    """构造 OpenAI 兼容的单次多图 user content（文本 + N 张 base64 JPEG image_url）。"""
    return [{"type": "text", "text": text}] + [
        {
            "type": "image_url",
            "image_url": {"url": f"data:image/jpeg;base64,{base64.b64encode(b).decode()}"},
        }
        for b in images
    ]


def _prompt_schema_json(schema: type[BaseModel]) -> str:
    """生成喂给模型的紧凑 JSON Schema（去掉冗余 title/default，保留 description 与结构）。"""
    def _clean(node: Any) -> Any:
        if isinstance(node, dict):
            return {
                k: _clean(v)
                for k, v in node.items()
                if k not in ("title", "default", "additionalProperties")
            }
        if isinstance(node, list):
            return [_clean(x) for x in node]
        return node

    return json.dumps(_clean(schema.model_json_schema()), ensure_ascii=False)


def _is_hard_quota_429(resp: httpx.Response) -> bool:
    """日配额/日额度耗尽的 429 原地重试无意义，应立即切换候选模型。"""
    if resp.status_code != 429:
        return False
    text = resp.text.lower()
    return "per day" in text or "perday" in text or "requests per day" in text


def _extract_json_object(text: str) -> str:
    """从模型输出中抽取第一个 JSON 对象（兼容 markdown 围栏与前后说明文字）。"""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        cleaned = "\n".join(line for line in lines if not line.strip().startswith("```")).strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object found in model output")
    return cleaned[start : end + 1]


async def _call_modelscope_chat(
    messages: list[dict[str, Any]],
    model: str,
    thinking: str | None = None,
) -> str:
    """调用 ModelScope OpenAI 兼容端点，返回助手消息文本。

    thinking=False 时使用 chat_template_kwargs 关闭思考链并采用快速参数；
    临时 429/503 与超时时短暂重试一次；日配额耗尽的 429 不原地重试直接抛出供上层切换。
    """
    api_key = settings.modelscope_api_key
    if not api_key:
        raise RuntimeError("modelscope api key missing")
    mode = _resolve_thinking_mode(thinking)
    enable_thinking = mode != "off"
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": 0.3 if enable_thinking else 0.2,
        "max_tokens": _modelscope_max_tokens(model) if enable_thinking else 32768,
    }
    if not enable_thinking:
        payload["chat_template_kwargs"] = {"enable_thinking": False}
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"}
    url = f"{settings.modelscope_base_url.rstrip('/')}/chat/completions"
    timeout_s = settings.modelscope_request_timeout
    for attempt in range(2):
        try:
            async with httpx.AsyncClient(timeout=timeout_s, headers=headers) as client:
                resp = await client.post(url, json=payload)
            hard_quota = _is_hard_quota_429(resp)
            if resp.status_code in (429, 503) and attempt == 0 and not hard_quota:
                logger.warning(
                    "modelscope throttled status=%s model=%s body=%s, retrying once",
                    resp.status_code, model, resp.text[:200],
                )
                await asyncio.sleep(1.0)
                continue
            if hard_quota:
                logger.warning("modelscope daily quota 429 model=%s, skip in-place retry", model)
            resp.raise_for_status()
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            if not content:
                raise ValueError("modelscope returned empty content")
            logger.debug("modelscope ok model=%s usage=%s", model, data.get("usage"))
            return str(content)
        except httpx.HTTPStatusError:
            raise
        except Exception as exc:  # noqa: BLE001 - 与上层统一降级为友好提示
            if attempt == 0 and isinstance(exc, (httpx.TimeoutException, httpx.ConnectError)):
                logger.warning(
                    "modelscope %s model=%s on first attempt, retrying once", type(exc).__name__, model
                )
                await asyncio.sleep(1.0)
                continue
            raise
    # range(2) 最后一轮只会 return 或 raise，正常逻辑不会走出循环
    raise RuntimeError("modelscope call failed")  # pragma: no cover


async def _analyze_via_modelscope[ReportT: BaseModel](
    compressed: bytes,
    system_prompt: str,
    schema: type[ReportT],
    user_text: str,
    model: str | None,
    thinking: str | None = None,
    extra_images: list[bytes] | None = None,
) -> ReportT | str:
    """走 ModelScope 后端并解析为已有契约模型；失败返回面向用户的友好字符串（与 Gemini 路径一致）。"""
    if not settings.modelscope_api_key:
        return "⚠️ AI 模型配置错误，请联系开发者。"
    effective_model = model if (model and "/" in model) else settings.modelscope_model
    schema_json = _prompt_schema_json(schema)
    light_extra = _LIGHT_THINKING_SUFFIX if _resolve_thinking_mode(thinking) == "light" else ""
    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": (
                system_prompt
                + _ALLERGEN_CHECK_SUFFIX
                + light_extra
                + "\n\nOutput ONLY a valid JSON object conforming to this JSON Schema "
                "(no markdown fences, no commentary):\n"
                + schema_json
            ),
        },
        {
            "role": "user",
            "content": _openai_image_content(user_text, [compressed] + list(extra_images or [])),
        },
    ]
    try:
        if thinking is not None:
            raw = await _call_modelscope_chat(messages, effective_model, thinking=thinking)
        else:
            raw = await _call_modelscope_chat(messages, effective_model)
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        logger.exception(
            "modelscope api error code=%s model=%s body=%s", code, effective_model, exc.response.text[:300]
        )
        if code == 429 or code == 503:
            return "⚠️ AI 服务当前繁忙，请 1 分钟后重试。"
        if code in (401, 403, 404):
            return "⚠️ AI 模型配置错误，请联系开发者。"
        return "⚠️ AI 解析失败，请稍后重试。"
    except Exception:
        logger.exception("modelscope unexpected error model=%s", effective_model)
        return "⚠️ AI 解析异常，请稍后重试。"
    try:
        return schema.model_validate_json(_extract_json_object(raw))
    except Exception:
        logger.exception("modelscope returned malformed json: %s", raw[:500])
        return "⚠️ AI 输出格式异常，请稍后重试。"


async def _call_sensenova_chat(messages: list[dict[str, Any]], model: str) -> str:
    """调用商汤 SenseNova OpenAI 兼容端点，返回助手消息文本。429/503 时重试一次。"""
    api_key = settings.sensenova_api_key
    if not api_key:
        raise RuntimeError("sensenova api key missing")
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.3,
        "max_tokens": settings.sensenova_max_tokens,
    }
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"}
    url = f"{settings.sensenova_base_url.rstrip('/')}/chat/completions"
    for attempt in range(2):
        try:
            async with httpx.AsyncClient(timeout=120.0, headers=headers) as client:
                resp = await client.post(url, json=payload)
            if resp.status_code in (429, 503) and attempt == 0:
                logger.warning(
                    "sensenova throttled status=%s model=%s body=%s, retrying once",
                    resp.status_code, model, resp.text[:200],
                )
                await asyncio.sleep(2.0)
                continue
            resp.raise_for_status()
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            if not content:
                raise ValueError("sensenova returned empty content")
            logger.debug("sensenova ok model=%s usage=%s", model, data.get("usage"))
            return str(content)
        except httpx.HTTPStatusError:
            raise
        except Exception as exc:  # noqa: BLE001 - 与上层统一降级为友好提示
            if attempt == 0 and isinstance(exc, (httpx.TimeoutException, httpx.ConnectError)):
                logger.warning(
                    "sensenova %s model=%s on first attempt, retrying once", type(exc).__name__, model
                )
                await asyncio.sleep(2.0)
                continue
            raise
    # range(2) 最后一轮只会 return 或 raise，正常逻辑不会走出循环
    raise RuntimeError("sensenova call failed")  # pragma: no cover


async def _analyze_via_sensenova[ReportT: BaseModel](
    compressed: bytes,
    system_prompt: str,
    schema: type[ReportT],
    user_text: str,
    model: str | None,
    extra_images: list[bytes] | None = None,
) -> ReportT | str:
    """走商汤 SenseNova 后端并解析为已有契约模型；失败返回面向用户的友好字符串。"""
    if not settings.sensenova_api_key:
        return "⚠️ AI 模型配置错误，请联系开发者。"
    effective_model = model or settings.sensenova_model
    schema_json = _prompt_schema_json(schema)
    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": (
                system_prompt
                + "\n\nOutput ONLY a valid JSON object conforming to this JSON Schema "
                "(no markdown fences, no commentary):\n"
                + schema_json
            ),
        },
        {
            "role": "user",
            "content": _openai_image_content(user_text, [compressed] + list(extra_images or [])),
        },
    ]
    try:
        raw = await _call_sensenova_chat(messages, effective_model)
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        logger.exception(
            "sensenova api error code=%s model=%s body=%s", code, effective_model, exc.response.text[:300]
        )
        if code == 429 or code == 503:
            return "⚠️ AI 服务当前繁忙，请稍后重试。"
        if code in (401, 403, 404):
            return "⚠️ AI 模型配置错误，请联系开发者。"
        return "⚠️ AI 解析失败，请稍后重试。"
    except Exception:
        logger.exception("sensenova unexpected error model=%s", effective_model)
        return "⚠️ AI 解析异常，请稍后重试。"
    try:
        return schema.model_validate_json(_extract_json_object(raw))
    except Exception:
        logger.exception("sensenova returned malformed json: %s", raw[:500])
        return "⚠️ AI 输出格式异常，请稍后重试。"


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
        "Scan the entire menu, including all sections, columns, and pages visible in the photo. "
        "List EVERY dish visible on the menu in the order it appears; do not summarize, skip, or cap "
        "the number of dishes. Only skip text that is completely illegible, and never invent dishes."
    )


async def analyze_menu_with_allergens(
    image_bytes: bytes,
    allergens: str,
    target_lang: str = "zh",
    home_currency: str | None = None,
    exchange_rate: float | None = None,
    grounding_context: str | None = None,
    model: str | None = None,
    max_dim: int | None = None,
    provider: str | None = None,
    thinking: str | None = None,
) -> MenuReport | str:
    """分析菜单图片，返回结构化 MenuReport 对象。

    失败路径返回 str（面向用户的友好提示），调用方据 isinstance 区分。
    model/max_dim 仅供离线评测对比候选模型与预处理尺寸，缺省走 settings 默认。
    """
    try:
        compressed = _compress_image(image_bytes) if max_dim is None else _compress_image(image_bytes, max_dim=max_dim)
    except Exception:
        logger.exception("image preprocess failed")
        return "⚠️ 图片格式无法识别，请重新拍摄一张清晰的菜单照片。"

    backend = _resolve_vision_backend(model, provider)
    if backend == "modelscope":
        prompt_ms = _build_system_prompt(allergens, target_lang, home_currency, exchange_rate, grounding_context)
        if thinking is not None:
            return await _analyze_via_modelscope(
                compressed, prompt_ms, MenuReport, "请分析这份菜单图片。", model, thinking=thinking
            )
        return await _analyze_via_modelscope(
            compressed, prompt_ms, MenuReport, "请分析这份菜单图片。", model
        )
    if backend == "sensenova":
        return await _analyze_via_sensenova(
            compressed,
            _build_system_prompt(allergens, target_lang, home_currency, exchange_rate, grounding_context),
            MenuReport,
            "请分析这份菜单图片。",
            model,
        )

    if not settings.gemini_api_key:
        return "⚠️ Gemini API Key 未配置，请配置 GEMINI_API_KEY 或切换识图后端。"

    try:
        response = await _client.aio.models.generate_content(
            model=model or settings.gemini_model,
            contents=[
                "请分析这份菜单图片。",
                types.Part.from_bytes(data=compressed, mime_type="image/jpeg"),
            ],  # type: ignore[arg-type]
            config=types.GenerateContentConfig(
                system_instruction=_build_system_prompt(
                    allergens,
                    target_lang,
                    home_currency,
                    exchange_rate,
                    grounding_context,
                ),
                response_mime_type="application/json",
                response_schema=MenuReport,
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
        allergens,
        target_lang,
        home_currency,
        exchange_rate,
        grounding_context,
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


_MODELSCOPE_FALLBACK_MODEL = "deepseek-ai/DeepSeek-V4.1-Flash-1017"
_MODELSCOPE_SECOND_MODEL = "Qwen/Qwen4-35B-A3B"


async def _analyze_visual_once(
    compressed: bytes,
    prompt: str,
    model: str | None,
    provider: str | None,
    thinking: str | None = None,
    extra_images: list[bytes] | None = None,
) -> VisualReport | str:
    """在单一后端上执行一次视觉分析并解析为 VisualReport，失败返回友好字符串；支持同菜单多页合并。"""
    backend = _resolve_vision_backend(model, provider)
    user_text = (
        _MULTI_PAGE_USER_PROMPT.format(count=len(extra_images) + 1)
        if extra_images
        else "请分析这张图片。"
    )
    if backend == "modelscope":
        if extra_images:
            return await _analyze_via_modelscope(
                compressed, prompt, VisualReport, user_text, model, thinking=thinking, extra_images=extra_images
            )
        if thinking is not None:
            return await _analyze_via_modelscope(
                compressed, prompt, VisualReport, user_text, model, thinking=thinking
            )
        return await _analyze_via_modelscope(
            compressed, prompt, VisualReport, user_text, model
        )
    if backend == "sensenova":
        if extra_images:
            return await _analyze_via_sensenova(
                compressed, prompt, VisualReport, user_text, model, extra_images=extra_images
            )
        return await _analyze_via_sensenova(
            compressed, prompt, VisualReport, user_text, model
        )

    if not settings.gemini_api_key:
        return "⚠️ Gemini API Key 未配置，请配置 GEMINI_API_KEY 或切换识图后端。"

    try:
        response = await _client.aio.models.generate_content(
            model=model or settings.gemini_model,
            contents=[
                user_text,
                *[
                    types.Part.from_bytes(data=b, mime_type="image/jpeg")
                    for b in [compressed] + list(extra_images or [])
                ],
            ],  # type: ignore[arg-type]
            config=types.GenerateContentConfig(
                system_instruction=prompt,
                response_mime_type="application/json",
                response_schema=VisualReport,
                temperature=0.3,
            ),
        )
    except errors.APIError as e:
        logger.exception("gemini visual api error code=%s message=%s", getattr(e, "code", "?"), str(e))
        code = getattr(e, "code", None)
        if code == 429:
            msg = (str(getattr(e, "message", "") or "") + str(e)).lower()
            if "per day" in msg or "perday" in msg:
                return "⚠️ Gemini 今日免费额度已用完，请切换识图后端或明天再试。"
            return "⚠️ AI 服务当前繁忙，请稍后重试。"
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


def _visual_fallback_candidates(model: str | None, provider: str | None) -> list[tuple[str, str]]:
    """生成视觉识图降级候选链 [(backend, resolved_model)]，按 (backend, model) 去重。

    顺序：用户/服务器主选 → 服务器配置的 ModelScope 模型（1017）→ 商汤 SenseNova（若配置 Key）
    → ModelScope Qwen4-35B-A3B → Gemini。
    """
    primary_backend = _resolve_vision_backend(model, provider)
    if primary_backend == "modelscope":
        ms_primary = model if (model and "/" in model) else settings.modelscope_model
        primary = ("modelscope", ms_primary)
    elif primary_backend == "sensenova":
        sn_primary = model if (model and model.startswith("sensenova-")) else settings.sensenova_model
        primary = ("sensenova", sn_primary)
    else:
        gem_primary = model if (model and "/" not in model) else settings.gemini_model
        primary = ("gemini", gem_primary)

    raw: list[tuple[str, str]] = [primary]
    if settings.modelscope_api_key:
        raw.append(("modelscope", settings.modelscope_model))
        raw.append(("modelscope", _MODELSCOPE_FALLBACK_MODEL))
    if settings.sensenova_api_key and settings.sensenova_model:
        raw.append(("sensenova", settings.sensenova_model))
    if settings.modelscope_api_key:
        raw.append(("modelscope", _MODELSCOPE_SECOND_MODEL))
    if settings.gemini_api_key:
        raw.append(("gemini", settings.gemini_model))

    ordered: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for item in raw:
        if item[1] and item not in seen:
            seen.add(item)
            ordered.append(item)
    return ordered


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
    model: str | None = None,
    max_dim: int | None = None,
    provider: str | None = None,
    allow_fallback: bool = False,
    thinking: str | None = None,
    fallback_budget_s: float = 100.0,
    extra_images: list[bytes] | None = None,
) -> VisualReport | str:
    """统一图片入口：自动判别 menu / dish / bill / unknown，填对应子报告。

    location 三层信号（bill OCR > destination_country > phone_country_hint）+
    用户偏好（disliked_ingredients / liked_flavors 软约束）通过 _build_visual_prompt
    注入到 system prompt 顶部。

    allow_fallback=True 时，当前选中的后端/模型失败（含 429/503/超时/解析失败）会自动尝试备用模型与后端。
    失败路径返回 str（面向用户的友好提示），调用方据 isinstance 区分。
    """
    try:
        compressed = _compress_image(image_bytes) if max_dim is None else _compress_image(image_bytes, max_dim=max_dim)
        compressed_extra = (
            [_compress_image(b) if max_dim is None else _compress_image(b, max_dim=max_dim) for b in extra_images]
            if extra_images
            else []
        )
    except Exception:
        logger.exception("image preprocess failed")
        return "⚠️ 图片格式无法识别，请重新拍摄一张清晰的照片。"

    prompt = _build_visual_prompt(
        allergens,
        target_lang,
        home_currency,
        exchange_rate,
        grounding_context,
        destination_country=destination_country,
        phone_country_hint=phone_country_hint,
        disliked_ingredients=disliked_ingredients,
        liked_flavors=liked_flavors,
    )

    extra_kw: dict[str, Any] = {"extra_images": compressed_extra} if compressed_extra else {}
    if not allow_fallback:
        once_kw = dict(extra_kw)
        if thinking is not None:
            once_kw["thinking"] = thinking
        return await _analyze_visual_once(compressed, prompt, model, provider, **once_kw)

    start_t = time.monotonic()
    last_error = "⚠️ AI 解析失败，请稍后重试。"
    for cand_provider, cand_model in _visual_fallback_candidates(model, provider):
        remaining = fallback_budget_s - (time.monotonic() - start_t)
        if remaining <= 0:
            logger.warning("visual fallback budget exhausted after %.1fs, stop chain", fallback_budget_s)
            break
        try:
            call_kw = dict(extra_kw)
            if thinking is not None:
                call_kw["thinking"] = thinking
            coro = _analyze_visual_once(compressed, prompt, cand_model, cand_provider, **call_kw)
            result = await asyncio.wait_for(coro, timeout=min(remaining, 60.0))
        except TimeoutError:
            logger.warning("visual candidate timeout backend=%s model=%s", cand_provider, cand_model)
            last_error = "⚠️ AI 服务响应超时，请稍后重试。"
            continue
        except Exception:
            logger.exception("visual candidate raised backend=%s model=%s", cand_provider, cand_model)
            continue
        if not isinstance(result, str):
            logger.info("visual analysis succeeded backend=%s model=%s", cand_provider, cand_model)
            return result
        logger.warning(
            "visual candidate failed backend=%s model=%s reason=%s", cand_provider, cand_model, result
        )
        last_error = result
    return last_error


def _main_cli() -> None:
    import asyncio
    import sys

    from logging_conf import setup_logging

    setup_logging(settings.log_level)
    if len(sys.argv) < 2:
        print("用法: python ai_engine.py <image_path> [allergens]")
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


if __name__ == "__main__":  # pragma: no cover
    _main_cli()
