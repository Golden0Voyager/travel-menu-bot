"""JWT 签发与校验（移动端认证）。"""

import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from config import settings

logger = logging.getLogger(__name__)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


def _now() -> datetime:
    return datetime.now(UTC)


def create_access_token(user_id: int) -> str:
    """签发短期 Access Token（默认 7 天）。"""
    if not settings.jwt_secret:
        raise RuntimeError("JWT secret is not configured")
    now = _now()
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(days=settings.jwt_access_token_expire_days),
        "aud": settings.jwt_audience,
        "iss": settings.jwt_issuer,
        "type": "access",
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_refresh_token(user_id: int) -> str:
    """签发长期 Refresh Token（默认 30 天），包含 jti 用于撤销。"""
    if not settings.jwt_secret:
        raise RuntimeError("JWT secret is not configured")
    now = _now()
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(days=settings.jwt_refresh_token_expire_days),
        "aud": settings.jwt_audience,
        "iss": settings.jwt_issuer,
        "type": "refresh",
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def verify_token(token: str, token_type: str | None = None) -> dict[str, Any]:
    """校验 JWT，可选限定 token_type ('access' | 'refresh')。

    失败时抛出 HTTPException(401)。
    """
    if not settings.jwt_secret:
        logger.warning("jwt secret missing")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="认证配置错误")

    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            audience=settings.jwt_audience,
            issuer=settings.jwt_issuer,
            options={"require": ["sub", "exp", "iat", "aud", "iss"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="token 已过期") from exc
    except jwt.InvalidTokenError as exc:
        logger.debug("jwt invalid: %s", exc)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="无效的 token") from exc

    if token_type and payload.get("type") != token_type:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="token 类型不匹配")

    return payload


async def get_current_user_id(token: str = Depends(oauth2_scheme)) -> int:
    """FastAPI Dependency：从 Authorization 头提取并校验 access token，返回 user_id。"""
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="缺少认证凭据")
    payload = verify_token(token, token_type="access")
    try:
        return int(payload["sub"])
    except (ValueError, TypeError) as exc:
        logger.warning("jwt sub invalid: %s", exc)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="无效的 token") from exc
