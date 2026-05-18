"""移动端业务逻辑：OAuth 登录、菜单分析任务调度。"""
import logging
import uuid
from typing import Any

from auth.jwt_auth import create_access_token, create_refresh_token
from config import settings
from database import get_user_profile_by_provider, upsert_user_by_provider
from models.schemas import TokenResponse
from services.oauth_verify import verify_apple_id_token, verify_google_id_token

logger = logging.getLogger(__name__)


async def login_with_oauth(provider: str, id_token: str) -> TokenResponse:
    """Apple/Google 登录：验签 → 查找/创建用户 → 签发 JWT。

    Raises:
        ValueError: 不支持的 provider。
        RuntimeError: OAuth 配置缺失或验签失败。
    """
    if provider == "apple":
        provider_user_id = await verify_apple_id_token(id_token)
    elif provider == "google":
        provider_user_id = await verify_google_id_token(id_token)
    else:
        raise ValueError(f"不支持的 OAuth 提供商: {provider}")

    user = get_user_profile_by_provider(provider, provider_user_id)
    if user:
        user_id = user["id"]
    else:
        user_id = upsert_user_by_provider(
            auth_provider=provider,
            provider_user_id=provider_user_id,
            target_language="zh",
            ui_language="en",
            home_currency="USD",
        )

    access_token = create_access_token(user_id)
    refresh_token = create_refresh_token(user_id)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.jwt_access_token_expire_days * 86400,
    )


def create_analysis_task(menu_tasks: dict[str, Any]) -> str:
    """创建菜单分析异步任务，返回 task_id。"""
    task_id = str(uuid.uuid4())
    menu_tasks[task_id] = {"status": "queued", "result": None}
    return task_id


def update_analysis_task(menu_tasks: dict[str, Any], task_id: str, status: str, result: str | None = None) -> None:
    """更新任务状态。"""
    if task_id in menu_tasks:
        menu_tasks[task_id]["status"] = status
        menu_tasks[task_id]["result"] = result


def get_analysis_task(menu_tasks: dict[str, Any], task_id: str) -> dict[str, Any] | None:
    """查询任务状态。"""
    return menu_tasks.get(task_id)
