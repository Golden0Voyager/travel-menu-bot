"""移动端 REST API 路由。"""

import json
import logging
from typing import Annotated, Any

import jwt
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Request, UploadFile, status

from auth.jwt_auth import create_access_token, create_refresh_token, get_current_user_id, verify_token
from config import settings
from database import (
    check_and_reserve_usage_by_id_async,
    clear_user_fcm_token,
    create_favorite,
    create_order,
    delete_favorite,
    delete_order,
    delete_user_data_cascade,
    get_favorites_by_user,
    get_menu_dish_by_session_and_seq,
    get_menu_dishes_by_session,
    get_menu_session_by_id,
    get_menu_sessions_by_user,
    get_orders_by_user,
    get_user_profile_by_id,
    get_user_profile_by_id_async,
    is_refresh_token_revoked,
    refund_usage_by_id_async,
    revoke_refresh_token,
    update_user_fcm_token,
    update_user_profile_by_id,
)
from dish_lore import LORE_UNAVAILABLE_TEXT, generate_dish_lore
from models.schemas import (
    AnalyzeResponse,
    BatchOrderPhraseRequest,
    BindPhoneRequest,
    DishLoreResponse,
    FavoriteResponse,
    FavoritesListResponse,
    FcmTokenRequest,
    GuestLoginRequest,
    LoginRequest,
    MenuDishResponse,
    MenuHistoryResponse,
    MenuSessionResponse,
    MessageResponse,
    OrderCreateRequest,
    OrderPhraseResponse,
    OrderResponse,
    OrdersListResponse,
    PhraseBlockResponse,
    PhraseItemResponse,
    TaskStatusResponse,
    TokenResponse,
    UploadSignatureResponse,
    UserProfileUpdateRequest,
    UserResponse,
    VerifyCodeRequest,
)
from services.cloudinary_service import generate_upload_signature
from services.mobile_service import (
    bind_phone_to_user,
    create_analysis_task,
    get_analysis_task,
    login_guest,
    login_with_oauth,
    send_phone_verification,
    update_analysis_task,
    verify_phone_code,
)
from services.phrase_generator import PhraseResult, generate_ordering_phrases

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1")

# 公网可选的识图模型白名单：只允许本次评测确认可用的 ModelScope 视觉模型，
# 避免任意 model ID 被请求选中带来费用或不可用风险。
ALLOWED_VISION_MODELS = frozenset(
    {
        "Qwen/Qwen3.5-397B-A17B",
        "Qwen/Qwen4-35B-A3B",
        "deepseek-ai/DeepSeek-V4.1-Flash-1214",
        "deepseek-ai/DeepSeek-V4.1-Flash-1017",
    }
)
ALLOWED_SENSENOVA_MODELS = frozenset(
    {
        "sensenova-6.9-flash",
        "sensenova-6.8-flash-lite",
        "sensenova-6.8-flash",
    }
)


@router.post("/auth/login", response_model=TokenResponse)
async def auth_login(body: LoginRequest) -> TokenResponse:
    """Apple / Google OAuth 登录。"""
    try:
        return await login_with_oauth(body.provider, body.id_token)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        logger.warning("oauth login runtime error: %s", exc)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="登录失败，请重试") from exc
    except ConnectionError as exc:
        logger.warning("oauth login connection error: %s", exc)
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="网络连接异常，请稍后重试") from exc
    except TimeoutError as exc:
        logger.warning("oauth login timeout: %s", exc)
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail="请求超时，请稍后重试") from exc


@router.post("/auth/guest", response_model=TokenResponse)
async def auth_guest(body: GuestLoginRequest) -> TokenResponse:
    """匿名设备登录（H5 验证阶段）。"""
    try:
        return await login_guest(body.device_id, body.ui_language)
    except RuntimeError as exc:
        logger.warning("guest login config error: %s", exc)
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="登录服务未配置") from exc


@router.post("/auth/refresh", response_model=TokenResponse)
async def auth_refresh(body: dict) -> TokenResponse:
    """用 Refresh Token 换取新的 Access Token。"""
    refresh_token = body.get("refresh_token", "")
    if not refresh_token:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="缺少 refresh_token")
    try:
        payload = verify_token(refresh_token, token_type="refresh")
        user_id = int(payload["sub"])
        jti = payload.get("jti")
        if jti and is_refresh_token_revoked(jti):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="refresh token 已被撤销")
    except HTTPException:
        raise
    except jwt.InvalidTokenError as exc:
        logger.debug("refresh token invalid: %s", exc)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="无效的 refresh token") from exc
    except (KeyError, ValueError) as exc:
        logger.debug("refresh token payload invalid: %s", exc)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="无效的 refresh token") from exc

    access_token = create_access_token(user_id)
    new_refresh_token = create_refresh_token(user_id)
    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        expires_in=settings.jwt_access_token_expire_days * 86400,
    )


@router.post("/auth/logout", response_model=MessageResponse)
async def auth_logout(body: dict) -> MessageResponse:
    """撤销 Refresh Token（退出登录）。"""
    refresh_token = body.get("refresh_token", "")
    if refresh_token:
        try:
            payload = verify_token(refresh_token, token_type="refresh")
            jti = payload.get("jti")
            if jti:
                revoke_refresh_token(jti)
                logger.info("refresh token revoked jti=%s", jti)
        except Exception:
            logger.debug("logout: failed to revoke token (already invalid)")
    return MessageResponse(message="退出成功")


@router.post("/auth/bind-phone", response_model=MessageResponse)
async def auth_bind_phone(
    body: BindPhoneRequest,
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> MessageResponse:
    """发送手机号绑定验证码（Twilio Verify SMS）。"""
    try:
        await send_phone_verification(body.phone_number)
        return MessageResponse(message="验证码已发送")
    except RuntimeError as exc:
        logger.warning("bind-phone config missing: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="短信服务未配置，请联系管理员",
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ConnectionError as exc:
        logger.warning("bind-phone connection error: %s", exc)
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="网络连接异常，请稍后重试") from exc
    except TimeoutError as exc:
        logger.warning("bind-phone timeout: %s", exc)
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail="请求超时，请稍后重试") from exc


@router.post("/auth/verify-code", response_model=MessageResponse)
async def auth_verify_code(
    body: VerifyCodeRequest,
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> MessageResponse:
    """校验验证码并绑定手机号。"""
    try:
        approved = await verify_phone_code(body.phone_number, body.code)
    except RuntimeError as exc:
        logger.warning("verify-code config missing: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="短信服务未配置，请联系管理员",
        ) from exc
    except ConnectionError as exc:
        logger.warning("verify-code connection error: %s", exc)
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="网络连接异常，请稍后重试") from exc
    except TimeoutError as exc:
        logger.warning("verify-code timeout: %s", exc)
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail="请求超时，请稍后重试") from exc

    if not approved:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="验证码错误或已过期")

    try:
        new_user_id = await bind_phone_to_user(user_id, body.phone_number)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ConnectionError as exc:
        logger.warning("bind-phone merge connection error: %s", exc)
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="网络连接异常，请稍后重试") from exc
    except TimeoutError as exc:
        logger.warning("bind-phone merge timeout: %s", exc)
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail="请求超时，请稍后重试") from exc

    # 如果发生合并，当前 JWT 的 user_id 可能已失效，提示客户端重新登录
    if new_user_id != user_id:
        return MessageResponse(message="绑定成功，数据已合并，请重新登录")
    return MessageResponse(message="绑定成功")


@router.get("/user/profile", response_model=UserResponse)
async def user_profile(user_id: Annotated[int, Depends(get_current_user_id)]) -> UserResponse:
    """获取当前登录用户信息。"""
    user = await get_user_profile_by_id_async(user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")
    return UserResponse(
        id=user["id"],
        target_language=user.get("target_language", "zh"),
        allergen_list=user.get("allergen_list"),
        ui_language=user.get("ui_language", "en"),
        home_currency=user.get("home_currency", "USD"),
        destination_country=user.get("destination_country"),
        daily_usage_count=user.get("daily_usage_count", 0),
        last_reset_date=user.get("last_reset_date"),
    )


async def _refund_usage_safely(user_id: int) -> None:
    """失败退还预扣配额；DB 异常只记日志，不覆盖任务的 failed 状态。"""
    try:
        await refund_usage_by_id_async(user_id)
    except Exception:
        logger.exception("refund usage failed user_id=%s", user_id)


async def _run_menu_analysis(
    request: Request,
    task_id: str,
    image_bytes: bytes,
    user_id: int,
    vision_provider: str | None = None,
    vision_model: str | None = None,
    thinking: str | None = None,
    extra_image_bytes: list[bytes] | None = None,
) -> None:
    """后台任务：调用 AI 引擎分析菜单图片（失败自动切换备用后端，失败任务退配额）。"""
    import ai_engine

    menu_tasks = request.app.state.menu_tasks
    update_analysis_task(menu_tasks, task_id, "processing")

    user = get_user_profile_by_id(user_id)
    allergens = user.get("allergen_list", "") if user else ""
    target_lang = user.get("target_language", "zh") if user else "zh"
    destination_country = user.get("destination_country") if user else None

    try:
        av_kwargs: dict[str, Any] = {
            "image_bytes": image_bytes,
            "allergens": allergens,
            "target_lang": target_lang,
            "destination_country": destination_country,
            "provider": vision_provider,
            "model": vision_model,
            "allow_fallback": True,
            "thinking": thinking,
        }
        if extra_image_bytes:
            av_kwargs["extra_images"] = extra_image_bytes
        result = await ai_engine.analyze_visual(**av_kwargs)
        if isinstance(result, str):
            update_analysis_task(menu_tasks, task_id, "failed", result)
            await _refund_usage_safely(user_id)
        else:
            from renderer import render_visual_report

            report_text = render_visual_report(result, target_lang)
            # 结构化报告：客户端（H5 / 小程序）用它原生渲染，避免解析 WhatsApp markdown
            if hasattr(result, "model_dump"):
                report_payload = result.model_dump(mode="json")
            elif isinstance(result, dict):
                report_payload = result
            else:
                report_payload = None
            session_id = None
            # Phase 3：持久化分析结果
            try:
                from services.shared_core import persist_analysis_result

                session_id = persist_analysis_result(user_id, result, report_text)
            except Exception:
                logger.exception("persist analysis result failed task=%s user_id=%s", task_id, user_id)
            update_analysis_task(menu_tasks, task_id, "completed", report_text, session_id, report_payload)

            # Phase 6：推送通知（分析完成时提醒用户）
            try:
                from services.push_service import send_push_to_user_async

                await send_push_to_user_async(
                    user_id,
                    title="菜单分析完成",
                    body="您的菜单已解析完毕，点击查看结果",
                    data={"screen": "result", "session_id": str(session_id) if session_id else ""},
                )
            except Exception:
                logger.exception("push notification failed task=%s user_id=%s", task_id, user_id)
    except Exception:
        logger.exception("menu analysis failed task=%s", task_id)
        update_analysis_task(menu_tasks, task_id, "failed", "分析失败，请稍后重试")
        await _refund_usage_safely(user_id)


# 允许上传的图片格式（MIME 类型 + 文件头魔术字节）
_ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
_MAX_IMAGE_SIZE = 10 * 1024 * 1024  # 10 MB
_MAX_UPLOAD_IMAGES = 6  # 单次合并识别最多页数


def _validate_image_content(image_bytes: bytes) -> bool:
    """通过文件头魔术字节校验图片格式（防 MIME 伪造）。"""
    if len(image_bytes) < 4:
        return False
    return (
        image_bytes[:3] == b"\xff\xd8\xff"
        or image_bytes[:4] == b"\x89\x50\x4e\x47"
        or (
            len(image_bytes) >= 12
            and image_bytes[:4] == b"\x52\x49\x46\x46"
            and image_bytes[8:12] == b"\x57\x45\x42\x50"
        )
    )


@router.post("/menu/analyze", response_model=AnalyzeResponse)
async def menu_analyze(
    request: Request,
    background_tasks: BackgroundTasks,
    user_id: Annotated[int, Depends(get_current_user_id)],
    image: Annotated[UploadFile | None, File()] = None,
    images: Annotated[list[UploadFile] | None, File()] = None,
    vision_provider: Annotated[str | None, Form()] = None,
    vision_model: Annotated[str | None, Form()] = None,
    thinking: Annotated[str | None, Form()] = None,
) -> AnalyzeResponse:
    """上传一张或多张同菜单图片合并识别（一次任务计一次额度）；兼容单文件 image 与多文件 images。"""
    if vision_provider not in ("gemini", "modelscope", "sensenova"):
        vision_provider = None
    is_ms_model = vision_model in ALLOWED_VISION_MODELS
    is_sn_model = vision_model in ALLOWED_SENSENOVA_MODELS
    if not (is_ms_model or is_sn_model):
        vision_model = None
    if vision_model:
        vision_provider = "sensenova" if is_sn_model else "modelscope"

    upload_files: list[UploadFile] = ([image] if image is not None else []) + list(images or [])
    if not upload_files:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请上传至少一张菜单图片")
    if len(upload_files) > _MAX_UPLOAD_IMAGES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"一次最多上传 {_MAX_UPLOAD_IMAGES} 张菜单图片",
        )

    allowed, remaining = await check_and_reserve_usage_by_id_async(user_id, settings.daily_limit)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="今日解析额度已用完，请明天再试",
        )

    all_bytes: list[bytes] = []
    try:
        for f in upload_files:
            if f.content_type not in _ALLOWED_IMAGE_TYPES:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"不支持的图片格式: {f.content_type}，仅支持 JPEG、PNG、WebP",
                )
            raw = await f.read()
            if len(raw) > _MAX_IMAGE_SIZE:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=f"图片过大，最大允许 {_MAX_IMAGE_SIZE // 1024 // 1024}MB",
                )
            if not _validate_image_content(raw):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="文件内容不是有效的图片格式",
                )
            all_bytes.append(raw)
    except HTTPException:
        await _refund_usage_safely(user_id)
        raise

    main_bytes = all_bytes[0]
    extra_bytes = all_bytes[1:]
    task_id = create_analysis_task(request.app.state.menu_tasks, user_id)
    thinking_clean = thinking if thinking in ("off", "light", "on") else None
    run_kwargs: dict[str, Any] = {}
    if thinking_clean is not None:
        run_kwargs["thinking"] = thinking_clean
    if extra_bytes:
        run_kwargs["extra_image_bytes"] = extra_bytes
    background_tasks.add_task(
        _run_menu_analysis, request, task_id, main_bytes, user_id, vision_provider, vision_model, **run_kwargs
    )

    return AnalyzeResponse(task_id=task_id, status="queued")


@router.get("/menu/analyze/{task_id}", response_model=TaskStatusResponse)
async def menu_analyze_status(
    request: Request,
    task_id: str,
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> TaskStatusResponse:
    """查询菜单分析任务状态。"""
    task = get_analysis_task(request.app.state.menu_tasks, task_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="任务不存在")
    if task.get("user_id") != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问此任务")
    return TaskStatusResponse(
        task_id=task_id,
        status=task["status"],
        result=task.get("result"),
        session_id=task.get("session_id"),
        report=task.get("report"),
    )


@router.get("/menu/history", response_model=MenuHistoryResponse)
async def menu_history(
    user_id: Annotated[int, Depends(get_current_user_id)],
    limit: int = 20,
) -> MenuHistoryResponse:
    """查询当前用户的菜单分析历史（最近 N 条）。"""
    sessions = get_menu_sessions_by_user(user_id, limit)
    items = [
        MenuSessionResponse(
            id=s["id"],
            created_at=s["created_at"],
            image_type=s.get("image_type", ""),
            result_text=s.get("result_text"),
        )
        for s in sessions
    ]
    return MenuHistoryResponse(sessions=items, total=len(items))


@router.get("/menu/{session_id}", response_model=MenuSessionResponse)
async def menu_session_detail(
    session_id: int,
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> MenuSessionResponse:
    """获取单条分析记录的完整详情（含菜品列表）。"""
    session = get_menu_session_by_id(session_id)
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="记录不存在")
    if session["user_id"] != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问该记录")

    dishes = get_menu_dishes_by_session(session_id)
    dish_items = [
        MenuDishResponse(
            seq=d["seq"],
            original_number=d.get("original_number"),
            original_name=d["original_name"],
            translated_name=d["translated_name"],
            safety=d["safety"],
            attributes=d.get("attributes", "").split(",") if d.get("attributes") else None,
            allergens=d.get("allergens", "").split(",") if d.get("allergens") else None,
        )
        for d in dishes
    ]

    report_payload = None
    if session.get("report_json"):
        try:
            report_payload = json.loads(session["report_json"])
        except ValueError:
            logger.warning("corrupt report_json session_id=%s", session_id)

    return MenuSessionResponse(
        id=session["id"],
        created_at=session["created_at"],
        image_type=session.get("image_type", ""),
        result_text=session.get("result_text"),
        dishes=dish_items,
        report=report_payload,
    )


# ========== P1: User Profile CRUD ==========


@router.put("/user/profile", response_model=UserResponse)
async def user_profile_update(
    body: UserProfileUpdateRequest,
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> UserResponse:
    """更新当前登录用户资料（部分更新）。"""
    user = get_user_profile_by_id(user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")

    update_data = {k: v for k, v in body.model_dump().items() if v is not None}
    if update_data:
        update_user_profile_by_id(user_id, **update_data)
        user = get_user_profile_by_id(user_id)

    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")

    return UserResponse(
        id=user["id"],
        target_language=user.get("target_language", "zh"),
        allergen_list=user.get("allergen_list"),
        ui_language=user.get("ui_language", "en"),
        home_currency=user.get("home_currency", "USD"),
        destination_country=user.get("destination_country"),
        daily_usage_count=user.get("daily_usage_count", 0),
        last_reset_date=user.get("last_reset_date"),
    )


@router.delete("/user/profile", response_model=MessageResponse)
async def user_profile_delete(
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> MessageResponse:
    """注销当前登录用户，删除所有个人数据。"""
    user = get_user_profile_by_id(user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")

    delete_user_data_cascade(user_id)
    return MessageResponse(message="账号已注销")


@router.post("/user/fcm-token", response_model=MessageResponse)
async def user_fcm_token_register(
    body: FcmTokenRequest,
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> MessageResponse:
    """注册/更新 FCM Token（Flutter 启动/Token 刷新时调用）。"""
    user = get_user_profile_by_id(user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")

    update_user_fcm_token(user_id, body.fcm_token, body.platform)
    return MessageResponse(message="推送 Token 已更新")


@router.delete("/user/fcm-token", response_model=MessageResponse)
async def user_fcm_token_unregister(
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> MessageResponse:
    """注销 FCM Token（用户退出登录时调用）。"""
    clear_user_fcm_token(user_id)
    return MessageResponse(message="推送 Token 已清除")


@router.get("/upload/signature", response_model=UploadSignatureResponse)
async def upload_signature(
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> UploadSignatureResponse:
    """获取 Cloudinary 上传签名（Flutter 客户端上传图片前调用）。"""
    try:
        sig = generate_upload_signature()
    except RuntimeError as exc:
        logger.warning("upload signature failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="图片存储服务未配置，请联系管理员",
        ) from exc
    return UploadSignatureResponse(**sig)


# ========== P2: Dish Interactions ==========


@router.post("/dishes/{session_id}/{seq}/order", response_model=OrderPhraseResponse)
async def dish_order_phrase(
    session_id: int,
    seq: int,
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> OrderPhraseResponse:
    """为指定菜品生成点餐话术。"""
    dish = get_menu_dish_by_session_and_seq(session_id, seq)
    if not dish:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="菜品不存在")

    user = get_user_profile_by_id(user_id)
    allergens = user.get("allergen_list", "") if user else ""
    destination_country = user.get("destination_country") if user else None
    ui_lang = (user.get("ui_language", "zh") if user else "zh") or "zh"
    translated_name = dish.get("translated_name")
    dish_translations = [translated_name] if translated_name else None

    result = await generate_ordering_phrases(
        [dish["original_name"]],
        allergens=allergens,
        user_lang=ui_lang,
        dish_translations=dish_translations,
        destination_country=destination_country,
    )
    return _phrase_to_response(result)


def _phrase_to_response(result: PhraseResult) -> OrderPhraseResponse:
    """将话术引擎 PhraseResult 统一转换为 REST OrderPhraseResponse。"""
    return OrderPhraseResponse(
        phrase_text=result.phrase_text,
        local_language_code=result.local_language_code or None,
        local_language_name=result.local_language_name or None,
        user_language_code=result.user_language_code or None,
        user_language_name=result.user_language_name or None,
        items=[PhraseItemResponse(**item.model_dump()) for item in result.items] or None,
        allergy_card=(
            PhraseBlockResponse(**result.allergy_card.model_dump()) if result.allergy_card else None
        ),
    )


@router.post("/dishes/{session_id}/order-batch", response_model=OrderPhraseResponse)
async def dishes_batch_order_phrase(
    session_id: int,
    body: BatchOrderPhraseRequest,
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> OrderPhraseResponse:
    """为同一份菜单中选中的多道菜按菜单顺序生成合并点单话术与合并过敏规避卡。"""
    seqs = sorted(set(body.seqs))
    if not seqs:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请至少选择一道菜")

    session = get_menu_session_by_id(session_id)
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="记录不存在")
    if session["user_id"] != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问该记录")

    dish_map = {d["seq"]: d for d in get_menu_dishes_by_session(session_id)}
    chosen = [dish_map[s] for s in seqs if s in dish_map]
    if not chosen:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="所选菜品不存在")

    user = get_user_profile_by_id(user_id) or {}
    allergens = user.get("allergen_list") or ""
    destination_country = user.get("destination_country")
    ui_lang = user.get("ui_language") or user.get("target_language") or "zh"

    result = await generate_ordering_phrases(
        [d["original_name"] for d in chosen],
        allergens=allergens,
        user_lang=ui_lang,
        dish_translations=[d.get("translated_name") or "" for d in chosen],
        destination_country=destination_country,
    )
    return _phrase_to_response(result)


def _resolve_lore_lang(requested: str | None, user: dict | None) -> str:
    """界面语言参数优先，其次 profile 的 ui_language / target_language，均不支持时回退 zh。"""
    candidates: list[str | None] = [requested]
    if user:
        candidates.extend([user.get("ui_language"), user.get("target_language")])
    for candidate in candidates:
        code = (candidate or "").strip().lower()
        if code in settings.supported_languages:
            return code
    return "zh"


@router.get("/dishes/{session_id}/{seq}/lore", response_model=DishLoreResponse)
async def dish_lore(
    session_id: int,
    seq: int,
    user_id: Annotated[int, Depends(get_current_user_id)],
    lang: str | None = None,
) -> DishLoreResponse:
    """获取指定菜品的背景介绍（与 WhatsApp `tell N` 共用完整 5 段式生成）。"""
    dish = get_menu_dish_by_session_and_seq(session_id, seq)
    if not dish:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="菜品不存在")

    user = get_user_profile_by_id(user_id)
    user_lang = _resolve_lore_lang(lang, user)
    allergens = (user.get("allergen_list") or "") if user else ""

    lore = await generate_dish_lore(
        original_name=dish["original_name"],
        translated_name=dish.get("translated_name") or dish["original_name"],
        user_lang=user_lang,
        allergens=allergens,
    )
    if lore == LORE_UNAVAILABLE_TEXT:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=lore)
    return DishLoreResponse(lore_text=lore)


# ========== P2: Favorites ==========


@router.post("/dishes/{session_id}/{seq}/favorite", response_model=FavoriteResponse)
async def favorite_create(
    session_id: int,
    seq: int,
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> FavoriteResponse:
    """收藏指定菜品。"""
    dish = get_menu_dish_by_session_and_seq(session_id, seq)
    if not dish:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="菜品不存在")

    fav_id = create_favorite(user_id, dish["id"])
    return FavoriteResponse(
        id=fav_id,
        dish_id=dish["id"],
        original_name=dish["original_name"],
        translated_name=dish.get("translated_name"),
        note=None,
        created_at="",
    )


@router.delete("/dishes/{session_id}/{seq}/favorite", response_model=MessageResponse)
async def favorite_delete(
    session_id: int,
    seq: int,
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> MessageResponse:
    """取消收藏指定菜品。"""
    dish = get_menu_dish_by_session_and_seq(session_id, seq)
    if not dish:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="菜品不存在")

    delete_favorite(user_id, dish["id"])
    return MessageResponse(message="已取消收藏")


@router.get("/dishes/favorites", response_model=FavoritesListResponse)
async def favorites_list(
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> FavoritesListResponse:
    """查询当前用户的收藏列表。"""
    rows = get_favorites_by_user(user_id)
    items = [
        FavoriteResponse(
            id=r["id"],
            dish_id=r["dish_id"],
            original_name=r["original_name"],
            translated_name=r.get("translated_name"),
            note=r.get("note"),
            created_at=r["created_at"],
        )
        for r in rows
    ]
    return FavoritesListResponse(items=items, total=len(items))


# ========== P2: Orders ==========


@router.post("/orders", response_model=OrderResponse)
async def order_create(
    body: OrderCreateRequest,
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> OrderResponse:
    """手动记录一笔消费。"""
    order_id = create_order(
        user_id=user_id,
        dish_name=body.dish_name,
        restaurant_name=body.restaurant_name,
        price_original=body.price_original,
        price_converted=body.price_converted,
        currency=body.currency,
        note=body.note,
    )
    return OrderResponse(
        id=order_id,
        dish_name=body.dish_name,
        restaurant_name=body.restaurant_name,
        price_original=body.price_original,
        price_converted=body.price_converted,
        currency=body.currency,
        created_at="",
        note=body.note,
    )


@router.get("/orders", response_model=OrdersListResponse)
async def orders_list(
    user_id: Annotated[int, Depends(get_current_user_id)],
    limit: int = 50,
    offset: int = 0,
) -> OrdersListResponse:
    """查询当前用户的消费记录（支持分页）。"""
    rows = get_orders_by_user(user_id, limit=limit, offset=offset)
    items = [
        OrderResponse(
            id=r["id"],
            dish_name=r["dish_name"],
            restaurant_name=r.get("restaurant_name"),
            price_original=r.get("price_original"),
            price_converted=r.get("price_converted"),
            currency=r.get("currency"),
            created_at=r["created_at"],
            note=r.get("note"),
        )
        for r in rows
    ]
    return OrdersListResponse(items=items, total=len(items))


@router.delete("/orders/{order_id}", response_model=MessageResponse)
async def order_delete(
    order_id: int,
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> MessageResponse:
    """删除指定消费记录。"""
    # 简单校验：先查再删（更严谨可单条查）
    user_orders = get_orders_by_user(user_id, limit=10000)
    if not any(o["id"] == order_id for o in user_orders):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="记录不存在")

    delete_order(order_id)
    return MessageResponse(message="记录已删除")
