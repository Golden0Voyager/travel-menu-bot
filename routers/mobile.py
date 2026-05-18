"""移动端 REST API 路由。"""
import logging
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Request, UploadFile, status

from auth.jwt_auth import create_access_token, create_refresh_token, get_current_user_id, verify_token
from config import settings
from database import (
    check_and_reserve_usage_by_id,
    get_menu_dishes_by_session,
    get_menu_session_by_id,
    get_menu_sessions_by_user,
    get_user_profile_by_id,
)
from models.schemas import (
    AnalyzeResponse,
    LoginRequest,
    MenuDishResponse,
    MenuHistoryResponse,
    MenuSessionResponse,
    TaskStatusResponse,
    TokenResponse,
    UserResponse,
)
from services.mobile_service import create_analysis_task, get_analysis_task, login_with_oauth, update_analysis_task

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1")


@router.post("/auth/login", response_model=TokenResponse)
async def auth_login(body: LoginRequest) -> TokenResponse:
    """Apple / Google OAuth 登录。"""
    try:
        return await login_with_oauth(body.provider, body.id_token)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception as exc:
        logger.warning("oauth login failed: %s", exc)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="登录失败，请重试")


@router.post("/auth/refresh", response_model=TokenResponse)
async def auth_refresh(body: dict) -> TokenResponse:
    """用 Refresh Token 换取新的 Access Token。"""
    refresh_token = body.get("refresh_token", "")
    if not refresh_token:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="缺少 refresh_token")
    try:
        payload = verify_token(refresh_token, token_type="refresh")
        user_id = int(payload["sub"])
    except HTTPException:
        raise
    except Exception as exc:
        logger.debug("refresh token invalid: %s", exc)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="无效的 refresh token")

    access_token = create_access_token(user_id)
    new_refresh_token = create_refresh_token(user_id)
    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        expires_in=settings.jwt_access_token_expire_days * 86400,
    )


@router.get("/user/profile", response_model=UserResponse)
async def user_profile(user_id: Annotated[int, Depends(get_current_user_id)]) -> UserResponse:
    """获取当前登录用户信息。"""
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


async def _run_menu_analysis(request: Request, task_id: str, image_bytes: bytes, user_id: int) -> None:
    """后台任务：调用 AI 引擎分析菜单图片。"""
    import ai_engine

    menu_tasks = request.app.state.menu_tasks
    update_analysis_task(menu_tasks, task_id, "processing")

    user = get_user_profile_by_id(user_id)
    allergens = user.get("allergen_list", "") if user else ""
    target_lang = user.get("target_language", "zh") if user else "zh"

    try:
        result = await ai_engine.analyze_visual(
            image_bytes=image_bytes,
            allergens=allergens,
            target_lang=target_lang,
        )
        if isinstance(result, str):
            update_analysis_task(menu_tasks, task_id, "completed", result)
        else:
            from renderer import render_visual_report
            report_text = render_visual_report(result, target_lang)
            update_analysis_task(menu_tasks, task_id, "completed", report_text)
            # Phase 3：持久化分析结果
            try:
                from services.shared_core import persist_analysis_result
                persist_analysis_result(user_id, result, report_text)
            except Exception:
                logger.exception("persist analysis result failed task=%s user_id=%s", task_id, user_id)
    except Exception as exc:
        logger.exception("menu analysis failed task=%s", task_id)
        update_analysis_task(menu_tasks, task_id, "failed", "分析失败，请稍后重试")


@router.post("/menu/analyze", response_model=AnalyzeResponse)
async def menu_analyze(
    request: Request,
    background_tasks: BackgroundTasks,
    user_id: Annotated[int, Depends(get_current_user_id)],
    image: Annotated[UploadFile, File(...)],
) -> AnalyzeResponse:
    """上传菜单图片，启动异步分析任务。"""
    allowed, remaining = check_and_reserve_usage_by_id(user_id, settings.daily_limit)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="今日解析额度已用完，请明天再试",
        )

    image_bytes = await image.read()
    task_id = create_analysis_task(request.app.state.menu_tasks)
    background_tasks.add_task(_run_menu_analysis, request, task_id, image_bytes, user_id)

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
    return TaskStatusResponse(
        task_id=task_id,
        status=task["status"],
        result=task.get("result"),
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

    return MenuSessionResponse(
        id=session["id"],
        created_at=session["created_at"],
        image_type=session.get("image_type", ""),
        result_text=session.get("result_text"),
        dishes=dish_items,
    )
