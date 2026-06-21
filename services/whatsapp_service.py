"""WhatsApp 专属工具函数与常量。不构造 HTTP Response，只返回字符串或操作数据结构。"""

import re
import time

from fastapi import FastAPI

_ALLERGY_PREFIX = "allergy:"
_LANG_PREFIX = "lang:"
_CURRENCY_PREFIX = "currency:"
_LOCATION_PREFIX = "location:"
_WHERE_PREFIX = "where:"
_DISLIKE_PREFIX = "dislike:"
_LIKE_PREFIX = "like:"
_ORDER_PREFIX = "order"
_TELL_PREFIX = "tell"
_DELETE_PREFIX = "delete:"
_HELP_TRIGGERS = {"help", "?", "/help", "帮助", "菜单", "命令"}
_TIPS_TRIGGERS = {"tips", "tip", "拍照", "拍照技巧"}
_GREETING_TRIGGERS = {"hi", "hello", "hey", "你好", "嗨", "您好", "哈喽"}
_FAVORITES_TRIGGERS = {"favorites", "fav", "我的收藏", "收藏列表"}
_RECORDS_TRIGGERS = {"records", "我的记录", "消费记录"}
_MAX_ALLERGY_LEN = 200
_MAX_LOCATION_LEN = 64
_MAX_QUESTION_LEN = 200
_ALLERGEN_SANITIZE_RE = re.compile(r"[^\w\s,一-鿿\-\+]", re.UNICODE)
_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
_ORDER_ARGS_RE = re.compile(r"^\s*order\s+([\d,\s]+)\s*$", re.IGNORECASE)
_TELL_ARGS_RE = re.compile(r"^\s*tell\s+(\d+)\s*$", re.IGNORECASE)
_SAVE_RE = re.compile(r"^\s*(?:save|收藏)\s+(\d+)\s*$", re.IGNORECASE)
_ATE_RE = re.compile(r"^\s*(?:ate|吃了|记录)\s+(.+)\s*$", re.IGNORECASE)
_PUNCT_NORMALIZE = re.compile(r"\s*[:：=]\s*")
_COMMA_NORMALIZE = re.compile(r"[，、]")
_MENU_CONTEXT_TTL = 1800  # 30 分钟


def _infer_destination_lang(ui_lang: str) -> str:
    """UI 语言即同时为目的地语；非东南亚则默认印尼语。"""
    if ui_lang in {"id", "ms", "th", "vi", "tl"}:
        return ui_lang
    return "id"


def _parse_order_indices(text: str, max_index: int) -> list[int]:
    """'order 1,3' → [0, 2]。无效返回空列表。"""
    m = _ORDER_ARGS_RE.match(text)
    if not m:
        return []
    try:
        indices = [int(x.strip()) - 1 for x in m.group(1).split(",") if x.strip()]
    except ValueError:
        return []
    return [i for i in indices if 0 <= i < max_index]


def _normalize_allergens(raw: str) -> str:
    cleaned = _ALLERGEN_SANITIZE_RE.sub("", raw).strip().lower()
    return ", ".join(p.strip() for p in cleaned.split(",") if p.strip())


def _user_lang(profile: dict | None) -> str:
    return (profile or {}).get("ui_language") or "en"


# --- 内存版菜单上下文（替代 Redis 的 session_state） ---


def _save_menu_context(app: FastAPI, whatsapp_id: str, dishes: list[dict]) -> None:
    app.state.menu_context[whatsapp_id] = (time.time(), dishes)


def _get_menu_context(app: FastAPI, whatsapp_id: str) -> list[dict]:
    entry = app.state.menu_context.get(whatsapp_id)
    if not entry:
        return []
    ts, dishes = entry
    if time.time() - ts > _MENU_CONTEXT_TTL:
        app.state.menu_context.pop(whatsapp_id, None)
        return []
    return dishes


def _clear_menu_context(app: FastAPI, whatsapp_id: str) -> None:
    app.state.menu_context.pop(whatsapp_id, None)
