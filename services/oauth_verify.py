"""Apple / Google id_token 校验（OAuth2 Sign-In）。【httpx + PyJWT + JWKS】"""

import logging
from typing import Any

import httpx
import jwt

from config import settings

logger = logging.getLogger(__name__)

APPLE_JWKS_URL = "https://appleid.apple.com/auth/keys"
GOOGLE_JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"


async def _fetch_jwks(url: str) -> Any:
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        return jwt.PyJWKSet(resp.text)  # type: ignore[arg-type]


async def verify_apple_id_token(id_token: str) -> str:
    """验证 Apple id_token，返回 provider_user_id（Apple 的 sub）。"""
    if not settings.apple_bundle_id:
        raise RuntimeError("Apple Bundle ID not configured")
    jwks = await _fetch_jwks(APPLE_JWKS_URL)
    kid = jwt.get_unverified_header(id_token).get("kid")
    if not kid:
        raise ValueError("Apple id_token missing kid header")
    signing_key = jwks.get_signing_key(kid)
    payload: dict[str, Any] = jwt.decode(
        id_token,
        signing_key.key,
        algorithms=["RS256"],
        audience=settings.apple_bundle_id,
        issuer="https://appleid.apple.com",
    )
    return payload["sub"]


async def verify_google_id_token(id_token: str) -> str:
    """验证 Google id_token，返回 provider_user_id（Google 的 sub）。"""
    if not settings.google_client_id:
        raise RuntimeError("Google Client ID not configured")
    jwks = await _fetch_jwks(GOOGLE_JWKS_URL)
    kid = jwt.get_unverified_header(id_token).get("kid")
    if not kid:
        raise ValueError("Google id_token missing kid header")
    signing_key = jwks.get_signing_key(kid)
    payload: dict[str, Any] = jwt.decode(
        id_token,
        signing_key.key,
        algorithms=["RS256"],
        audience=settings.google_client_id,
        issuer=["https://accounts.google.com", "accounts.google.com"],
    )
    return payload["sub"]


async def verify_wechat_code(code: str) -> str:
    """微信登录：用临时 code 换取 openid，返回 provider_user_id（openid）。

    微信 OAuth2 文档：https://developers.weixin.qq.com/doc/oplatform/Mobile_App/WeChat_Login/Development_Guide.html
    """
    if not settings.wechat_app_id or not settings.wechat_app_secret:
        raise RuntimeError("微信 AppID / AppSecret 未配置")

    token_url = (
        "https://api.weixin.qq.com/sns/oauth2/access_token"
        f"?appid={settings.wechat_app_id}"
        f"&secret={settings.wechat_app_secret}"
        f"&code={code}"
        "&grant_type=authorization_code"
    )
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(token_url)
        resp.raise_for_status()
        data: dict[str, Any] = resp.json()

    if "errcode" in data:
        logger.warning("wechat oauth error: %s %s", data.get("errcode"), data.get("errmsg"))
        raise ValueError(f"微信登录失败: {data.get('errmsg', '未知错误')}")

    openid = data.get("openid")
    if not openid:
        raise ValueError("微信登录返回数据缺少 openid")

    logger.info("wechat login success, openid=%s...", openid[:8])
    return openid
