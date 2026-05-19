"""Firebase Cloud Messaging 推送服务。"""
from __future__ import annotations

import asyncio
import logging
from typing import Any

from config import settings

logger = logging.getLogger(__name__)

# 懒加载：只在首次发送推送时初始化 firebase_admin
_initialized = False


def _ensure_initialized() -> bool:
    """确保 firebase_admin 已初始化；返回是否成功。"""
    global _initialized
    if _initialized:
        return True

    if not settings.firebase_service_account_path:
        logger.warning("FIREBASE_SERVICE_ACCOUNT_PATH not set, push notifications disabled")
        return False

    try:
        import firebase_admin
        from firebase_admin import credentials, messaging

        cred = credentials.Certificate(settings.firebase_service_account_path)
        firebase_admin.initialize_app(cred)
        _initialized = True
        logger.info("Firebase Admin SDK initialized for push notifications")
        return True
    except Exception as exc:
        logger.error("Firebase Admin SDK init failed: %s", exc)
        return False


def send_push(
    fcm_token: str,
    title: str,
    body: str,
    data: dict[str, str] | None = None,
) -> str | None:
    """向单个设备发送推送通知。

    Args:
        fcm_token: 设备 FCM Token。
        title: 通知标题。
        body: 通知正文。
        data: 自定义数据载荷（如 {"screen": "result"}）。

    Returns:
        成功时返回 message_id，失败时返回 None。
    """
    if not _ensure_initialized():
        return None

    try:
        from firebase_admin import messaging

        message = messaging.Message(
            notification=messaging.Notification(title=title, body=body),
            data=data or {},
            token=fcm_token,
            android=messaging.AndroidConfig(
                notification=messaging.AndroidNotification(
                    channel_id="high_importance",
                    priority="high",
                ),
                priority="high",
            ),
            apns=messaging.APNSConfig(
                payload=messaging.APNSPayload(
                    aps=messaging.Aps(
                        alert=messaging.ApsAlert(title=title, body=body),
                        badge=1,
                        sound="default",
                    ),
                ),
            ),
        )
        message_id = messaging.send(message)
        logger.info("Push sent successfully: %s", message_id)
        return message_id
    except Exception as exc:
        logger.error("Push send failed: %s", exc)
        return None


def send_push_to_user(
    user_id: int,
    title: str,
    body: str,
    data: dict[str, str] | None = None,
) -> str | None:
    """通过 user_id 查找 FCM Token 并发送推送。"""
    from database import get_user_fcm_token

    token = get_user_fcm_token(user_id)
    if not token:
        logger.debug("No FCM token for user %s, skip push", user_id)
        return None
    return send_push(token, title, body, data)


async def send_push_async(
    fcm_token: str,
    title: str,
    body: str,
    data: dict[str, str] | None = None,
) -> str | None:
    """异步发送推送（在线程池中执行同步 FCM SDK）。"""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, send_push, fcm_token, title, body, data)


async def send_push_to_user_async(
    user_id: int,
    title: str,
    body: str,
    data: dict[str, str] | None = None,
) -> str | None:
    """异步通过 user_id 发送推送。"""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, send_push_to_user, user_id, title, body, data)
