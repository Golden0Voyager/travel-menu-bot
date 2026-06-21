"""管理员后台认证（独立账号体系）。

与移动端 JWT（auth/jwt_auth.py）解耦，使用独立的 audience 和 token type。
"""

import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from config import settings

logger = logging.getLogger(__name__)

oauth2_admin_scheme = OAuth2PasswordBearer(tokenUrl="/admin/api/v1/auth/login", auto_error=False)

_ADMIN_AUDIENCE = "tmb-admin"
_ADMIN_ISSUER = "tmb-admin-api"


def _now() -> datetime:
    return datetime.now(UTC)


def hash_password(password: str) -> str:
    """bcrypt 哈希密码。"""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    """bcrypt 校验密码。"""
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


def _get_admin_secret() -> str:
    """获取管理员 JWT 密钥，强制独立配置且与移动端密钥不同。"""
    secret = settings.admin_jwt_secret
    if not secret:
        raise RuntimeError("ADMIN_JWT_SECRET is required")
    if secret == settings.jwt_secret:
        raise RuntimeError("ADMIN_JWT_SECRET must be different from JWT_SECRET")
    return secret


def create_admin_token(admin_id: int, role: str, tenant_id: int | None = None) -> str:
    """签发管理员 Access Token（默认 24 小时）。"""
    secret = _get_admin_secret()
    now = _now()
    payload: dict[str, Any] = {
        "sub": str(admin_id),
        "role": role,
        "iat": now,
        "exp": now + timedelta(hours=settings.admin_jwt_expire_hours),
        "aud": _ADMIN_AUDIENCE,
        "iss": _ADMIN_ISSUER,
        "type": "admin",
    }
    if tenant_id is not None:
        payload["tenant_id"] = tenant_id
    return jwt.encode(payload, secret, algorithm="HS256")


def verify_admin_token(token: str) -> dict[str, Any]:
    """校验管理员 JWT。

    失败时抛出 HTTPException(401)。
    """
    try:
        secret = _get_admin_secret()
    except RuntimeError as exc:
        logger.warning("admin jwt config error: %s", exc)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="认证配置错误") from exc

    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            audience=_ADMIN_AUDIENCE,
            issuer=_ADMIN_ISSUER,
            options={"require": ["sub", "exp", "iat", "aud", "iss"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="token 已过期") from exc
    except jwt.InvalidTokenError as exc:
        logger.debug("admin jwt invalid: %s", exc)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="无效的 token") from exc

    if payload.get("type") != "admin":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="token 类型不匹配")

    return payload


async def get_current_admin(token: str = Depends(oauth2_admin_scheme)) -> dict[str, Any]:
    """FastAPI Dependency：提取并校验 admin token，返回 payload（含 role）。"""
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="缺少认证凭据")
    return verify_admin_token(token)


def require_role(*allowed_roles: str):
    """工厂函数：生成只允许指定角色的依赖。"""

    async def _check_role(admin: Annotated[dict[str, Any], Depends(get_current_admin)]) -> dict[str, Any]:
        role = admin.get("role", "")
        if role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="权限不足",
            )
        return admin

    return _check_role
