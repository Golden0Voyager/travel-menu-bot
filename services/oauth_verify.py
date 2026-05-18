"""Apple / Google id_token 校验（OAuth2 Sign-In）。【httpx + PyJWT + JWKS】"""
import logging
from typing import Any

import httpx
import jwt

from config import settings

logger = logging.getLogger(__name__)

APPLE_JWKS_URL = "https://appleid.apple.com/auth/keys"
GOOGLE_JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"


async def _fetch_jwks(url: str) -> jwt.PyJWKSet:
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        return jwt.PyJWKSet(resp.text)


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
