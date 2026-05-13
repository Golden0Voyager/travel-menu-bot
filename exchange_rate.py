"""汇率缓存：每日从 frankfurter.dev 拉取，存 Redis（TTL 25h）。"""
import json
import logging

import aiohttp

from config import settings

logger = logging.getLogger(__name__)

_REDIS_KEY = "exchange_rates:latest"
_CACHE_TTL = 90000  # 25 小时，确保跨天仍有数据
_BASE_CURRENCY = "IDR"


async def fetch_rates_from_api() -> dict[str, float] | None:
    """直接调 frankfurter.dev 取最新汇率，不涉及任何缓存。基于 IDR。"""
    url = f"{settings.exchange_rate_api_url}?base={_BASE_CURRENCY}"
    try:
        async with aiohttp.ClientSession(trust_env=True) as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if resp.status != 200:
                    logger.warning("exchange rate API returned %d", resp.status)
                    return None
                data = await resp.json()
    except Exception:
        logger.exception("exchange rate fetch failed")
        return None

    rates = data.get("rates", {})
    if not rates:
        logger.warning("exchange rate API returned empty rates")
        return None
    rates[_BASE_CURRENCY] = 1.0
    return rates


async def refresh_exchange_rates(redis) -> dict[str, float] | None:
    """从 API 拉取最新汇率并缓存到 Redis（25h TTL）。"""
    rates = await fetch_rates_from_api()
    if rates is None:
        return None
    await redis.set(_REDIS_KEY, json.dumps(rates), ex=_CACHE_TTL)
    logger.info("exchange rates cached: %d currencies", len(rates))
    return rates


async def get_exchange_rates(redis) -> dict[str, float] | None:
    """从 Redis 读取缓存的汇率。无缓存则尝试刷新一次。"""
    raw = await redis.get(_REDIS_KEY)
    if raw:
        return json.loads(raw)
    return await refresh_exchange_rates(redis)


def convert_price(amount_idr: float, target_currency: str, rates: dict[str, float]) -> float | None:
    """将 IDR 金额换算为目标货币。汇率不可用则返回 None。"""
    rate = rates.get(target_currency.upper())
    if rate is None or rate == 0:
        return None
    return amount_idr * rate
