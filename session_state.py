"""会话状态存储：最近一次菜单的菜名列表，用于关联 'order N' 指令。

存 Redis，30 分钟 TTL，不污染 SQLite。
"""

import json
import logging

logger = logging.getLogger(__name__)

_MENU_KEY_PREFIX = "menu_ctx:"
_TTL_SECONDS = 1800  # 30 minutes


def _key(whatsapp_id: str) -> str:
    return _MENU_KEY_PREFIX + whatsapp_id


async def save_menu_context(redis, whatsapp_id: str, dish_names: list[str]) -> None:
    """暂存用户最近一次菜单分析的菜名列表。"""
    if not dish_names:
        return
    await redis.set(_key(whatsapp_id), json.dumps(dish_names, ensure_ascii=False), ex=_TTL_SECONDS)


async def get_menu_context(redis, whatsapp_id: str) -> list[str]:
    """读取最近一次菜单的菜名列表。返回空列表表示已过期或未保存。"""
    raw = await redis.get(_key(whatsapp_id))
    if not raw:
        return []
    try:
        return json.loads(raw)
    except Exception:
        logger.exception("malformed menu context user=%s", whatsapp_id)
        return []


async def clear_menu_context(redis, whatsapp_id: str) -> None:
    await redis.delete(_key(whatsapp_id))
