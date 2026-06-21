"""Cloudinary 签名上传服务。"""

import time

from cloudinary.utils import api_sign_request

from config import settings


def _ensure_configured() -> None:
    if not settings.cloudinary_cloud_name or not settings.cloudinary_api_secret:
        raise RuntimeError("Cloudinary 配置不完整，请检查环境变量")


def generate_upload_signature() -> dict:
    """为 Flutter 客户端生成一次性上传签名。"""
    _ensure_configured()

    timestamp = int(time.time())
    params_to_sign: dict[str, int | str] = {"timestamp": timestamp}
    if settings.cloudinary_upload_preset:
        params_to_sign["upload_preset"] = settings.cloudinary_upload_preset

    signature = api_sign_request(params_to_sign, settings.cloudinary_api_secret)
    return {
        "signature": signature,
        "timestamp": timestamp,
        "api_key": settings.cloudinary_api_key,
        "cloud_name": settings.cloudinary_cloud_name,
        "upload_preset": settings.cloudinary_upload_preset,
    }
