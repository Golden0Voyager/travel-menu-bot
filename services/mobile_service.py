"""移动端业务逻辑：OAuth 登录、菜单分析任务调度、手机号绑定。"""

import asyncio
import hashlib
import logging
import time
import uuid
from typing import Any

from twilio.rest import Client as TwilioClient

from auth.jwt_auth import create_access_token, create_refresh_token
from config import settings
from database import (
    get_user_profile_by_id,
    get_user_profile_by_phone,
    get_user_profile_by_provider,
    merge_users,
    update_user_profile_by_id,
    upsert_user_by_provider,
)
from models.schemas import TokenResponse
from services.oauth_verify import verify_apple_id_token, verify_google_id_token, verify_wechat_code

logger = logging.getLogger(__name__)


def _get_twilio_verify_client() -> TwilioClient:
    return TwilioClient(settings.twilio_account_sid, settings.twilio_auth_token)


def _normalize_phone(phone: str) -> str:
    """统一手机号格式为 E.164。"""
    phone = phone.strip().replace(" ", "").replace("-", "")
    if not phone.startswith("+"):
        raise ValueError("手机号必须以 + 开头的 E.164 格式")
    return phone


async def send_phone_verification(phone_number: str) -> str:
    """通过 Twilio Verify 发送 SMS 验证码。

    Raises:
        RuntimeError: Twilio Verify 配置缺失。
        Exception: Twilio API 调用失败。
    """
    normalized = _normalize_phone(phone_number)

    if not settings.twilio_verify_service_sid:
        raise RuntimeError("Twilio Verify Service SID 未配置")

    client = _get_twilio_verify_client()

    def _send() -> Any:
        return client.verify.v2.services(settings.twilio_verify_service_sid).verifications.create(
            to=normalized, channel="sms"
        )

    verification = await asyncio.to_thread(_send)
    logger.info("verification sent to %s status=%s", normalized, verification.status)
    return str(verification.sid)


async def verify_phone_code(phone_number: str, code: str) -> bool:
    """校验 Twilio Verify 验证码。

    Returns:
        bool: True 表示验证成功。
    """
    if not settings.twilio_verify_service_sid:
        raise RuntimeError("Twilio Verify Service SID 未配置")

    normalized = _normalize_phone(phone_number)
    client = _get_twilio_verify_client()

    def _check() -> Any:
        return client.verify.v2.services(settings.twilio_verify_service_sid).verification_checks.create(
            to=normalized, code=code
        )

    result = await asyncio.to_thread(_check)
    logger.info("verification check for %s status=%s", normalized, result.status)
    return result.status == "approved"


async def bind_phone_to_user(user_id: int, phone_number: str) -> int:
    """将手机号绑定到当前用户。

    如果该手机号已有 WhatsApp 记录：
      - 合并策略：以 WhatsApp 记录为基准，App 数据补充空字段。
      - 删除重复的 App 记录，保留 WhatsApp 记录的 id 作为统一用户 ID。

    Returns:
        绑定/合并后的 user_id。
    """
    normalized = _normalize_phone(phone_number)

    existing = get_user_profile_by_phone(normalized)
    if existing and existing["id"] == user_id:
        # 已经是该用户，无需操作
        return user_id

    if existing and existing.get("auth_provider") == "whatsapp":
        # 需要合并：WhatsApp 记录优先
        wa_user_id = existing["id"]
        app_user_id = user_id

        # 更新 App 用户的 provider 信息到 WhatsApp 记录（保留 OAuth 登录能力）
        app_user = get_user_profile_by_id(app_user_id)
        if app_user:
            # 把 OAuth provider 信息迁移到 WhatsApp 记录上
            oauth_provider = app_user.get("auth_provider")
            oauth_user_id = app_user.get("provider_user_id")
            if oauth_provider and oauth_provider != "whatsapp" and oauth_user_id:
                update_user_profile_by_id(
                    wa_user_id,
                    auth_provider=oauth_provider,
                    provider_user_id=oauth_user_id,
                )

        merged_id = merge_users(wa_user_id, app_user_id)
        return merged_id

    # 没有冲突，直接更新当前用户的 phone_number
    update_user_profile_by_id(user_id, phone_number=normalized)
    return user_id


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
    elif provider == "wechat":
        provider_user_id = await verify_wechat_code(id_token)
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


async def login_guest(device_id: str, ui_language: str = "zh") -> TokenResponse:
    """H5 验证阶段的匿名登录：device_id → 稳定 user_id。

    仅存 device_id 的 SHA-256，不落库原始指纹。device_id 由客户端用
    crypto.randomUUID() 生成（不可枚举），相当于一次性的设备口令。
    """
    fingerprint = hashlib.sha256(device_id.encode("utf-8")).hexdigest()
    user = get_user_profile_by_provider("guest", fingerprint)
    if user:
        user_id = user["id"]
    else:
        user_id = upsert_user_by_provider(
            auth_provider="guest",
            provider_user_id=fingerprint,
            target_language="zh",
            ui_language=ui_language,
            home_currency="CNY",
        )

    return TokenResponse(
        access_token=create_access_token(user_id),
        refresh_token=create_refresh_token(user_id),
        expires_in=settings.jwt_access_token_expire_days * 86400,
    )


def create_analysis_task(menu_tasks: dict[str, Any], user_id: int) -> str:
    """创建菜单分析异步任务，返回 task_id。"""
    task_id = str(uuid.uuid4())
    menu_tasks[task_id] = {"status": "queued", "result": None, "user_id": user_id, "created_at": time.time()}
    return task_id


def update_analysis_task(
    menu_tasks: dict[str, Any],
    task_id: str,
    status: str,
    result: str | None = None,
    session_id: int | None = None,
    report: dict[str, Any] | None = None,
) -> None:
    """更新任务状态。report 为结构化报告，供客户端原生渲染。"""
    if task_id in menu_tasks:
        menu_tasks[task_id]["status"] = status
        menu_tasks[task_id]["result"] = result
        if session_id is not None:
            menu_tasks[task_id]["session_id"] = session_id
        if report is not None:
            menu_tasks[task_id]["report"] = report


def get_analysis_task(menu_tasks: dict[str, Any], task_id: str) -> dict[str, Any] | None:
    """查询任务状态。"""
    return menu_tasks.get(task_id)
