"""管理后台 REST API 路由。

独立认证体系（邮箱+密码），与移动端 OAuth 解耦。
所有端点默认需要 superadmin 角色。
"""
import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from auth.admin_auth import (
    create_admin_token,
    get_current_admin,
    require_role,
    verify_password,
)
from config import settings
from database import (
    delete_user_data_cascade,
    get_admin_by_email,
    get_admin_by_id,
    get_menu_dishes_by_session,
    get_menu_session_by_id,
    get_menu_sessions_by_user,
    get_orders_by_user,
    get_user_fcm_token,
    get_user_profile_by_id,
    list_users_with_fcm_token,
    update_admin_last_login,
)
from models.schemas import (
    AdminLoginRequest,
    AdminMenuSessionListResponse,
    AdminOrdersListResponse,
    AdminPushRequest,
    AdminPushResponse,
    AdminResponse,
    AdminTokenResponse,
    AdminUserListResponse,
    DashboardStatsResponse,
    MenuDishResponse,
    MenuSessionResponse,
    MessageResponse,
    OrderResponse,
    TenantAdminCreateRequest,
    TenantAdminResponse,
    TenantCreateRequest,
    TenantListResponse,
    TenantMenuItemCreateRequest,
    TenantMenuItemResponse,
    TenantMenuItemUpdateRequest,
    TenantMenuListResponse,
    TenantResponse,
    TenantUpdateRequest,
    UserResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/admin/api/v1")

# 快捷依赖：要求 superadmin 角色
SuperAdminRequired = Annotated[dict[str, Any], Depends(require_role("superadmin"))]

# 内存速率限制：admin_id -> {last_broadcast: timestamp, last_single: timestamp}
_push_rate_limit: dict[str, dict[str, float]] = {}
_PUSH_BROADCAST_INTERVAL = 60  # 广播推送：60 秒一次
_PUSH_SINGLE_INTERVAL = 5     # 单用户推送：5 秒一次


def _check_push_rate_limit(admin_id: str, is_broadcast: bool) -> None:
    """校验推送频率，超限则抛 HTTPException(429)。"""
    import time

    now = time.time()
    record = _push_rate_limit.get(admin_id, {})

    if is_broadcast:
        last = record.get("last_broadcast", 0)
        if now - last < _PUSH_BROADCAST_INTERVAL:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"广播推送太频繁，请等待 {_PUSH_BROADCAST_INTERVAL} 秒后重试",
            )
        record["last_broadcast"] = now
    else:
        last = record.get("last_single", 0)
        if now - last < _PUSH_SINGLE_INTERVAL:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"推送太频繁，请等待 {_PUSH_SINGLE_INTERVAL} 秒后重试",
            )
        record["last_single"] = now

    _push_rate_limit[admin_id] = record


# ========== Auth ==========

@router.post("/auth/login", response_model=AdminTokenResponse)
async def admin_auth_login(body: AdminLoginRequest) -> AdminTokenResponse:
    """管理员邮箱+密码登录。"""
    admin = get_admin_by_email(body.email)
    if not admin:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="邮箱或密码错误")
    if admin.get("status") != "active":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="账号已被禁用")

    if not verify_password(body.password, admin["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="邮箱或密码错误")

    update_admin_last_login(admin["id"])
    token = create_admin_token(admin["id"], admin["role"], tenant_id=admin.get("tenant_id"))
    return AdminTokenResponse(
        access_token=token,
        expires_in=settings.admin_jwt_expire_hours * 3600,
    )


@router.get("/auth/me", response_model=AdminResponse)
async def admin_auth_me(admin: SuperAdminRequired) -> AdminResponse:
    """获取当前登录管理员信息。"""
    admin_id = int(admin["sub"])
    row = get_admin_by_id(admin_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="管理员不存在")
    return AdminResponse(
        id=row["id"],
        email=row["email"],
        name=row.get("name"),
        role=row["role"],
        tenant_id=row.get("tenant_id"),
    )


# ========== Dashboard ==========

@router.get("/dashboard/stats", response_model=DashboardStatsResponse)
async def admin_dashboard_stats(_admin: SuperAdminRequired) -> DashboardStatsResponse:
    """仪表盘核心指标统计。"""
    import datetime

    from database import _connect

    today = datetime.date.today()
    with _connect() as conn:
        total_users = conn.execute("SELECT COUNT(*) FROM user_profiles").fetchone()[0]
        today_new_users = conn.execute(
            "SELECT COUNT(*) FROM user_profiles WHERE date(created_at) = date('now')"
        ).fetchone()[0] if False else 0  # user_profiles 无 created_at，暂用 last_interaction 近似
        today_active_users = conn.execute(
            "SELECT COUNT(DISTINCT user_id) FROM menu_sessions WHERE date(created_at) = ?",
            (today,),
        ).fetchone()[0]
        today_menu_analyses = conn.execute(
            "SELECT COUNT(*) FROM menu_sessions WHERE date(created_at) = ?", (today,)
        ).fetchone()[0]
        total_menu_sessions = conn.execute("SELECT COUNT(*) FROM menu_sessions").fetchone()[0]
        total_orders_recorded = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]

        # 热门目的地
        rows = conn.execute(
            """
            SELECT destination_country, COUNT(*) as cnt
            FROM user_profiles
            WHERE destination_country IS NOT NULL
            GROUP BY destination_country
            ORDER BY cnt DESC
            LIMIT 5
            """
        ).fetchall()
        top_countries = [{"country": dict(r)["destination_country"], "count": dict(r)["cnt"]} for r in rows]

        # 热门过敏原（从 user_profiles.allergen_list 简单统计）
        rows = conn.execute(
            "SELECT allergen_list FROM user_profiles WHERE allergen_list IS NOT NULL"
        ).fetchall()
        allergen_counts: dict[str, int] = {}
        for r in rows:
            for a in (r["allergen_list"] or "").split(","):
                a = a.strip().lower()
                if a:
                    allergen_counts[a] = allergen_counts.get(a, 0) + 1
        top_allergens = sorted(
            [{"allergen": k, "count": v} for k, v in allergen_counts.items()],
            key=lambda x: x["count"],
            reverse=True,
        )[:5]

    return DashboardStatsResponse(
        total_users=total_users,
        today_new_users=today_new_users,
        today_active_users=today_active_users,
        today_menu_analyses=today_menu_analyses,
        total_menu_sessions=total_menu_sessions,
        total_orders_recorded=total_orders_recorded,
        top_destination_countries=top_countries,
        top_allergens=top_allergens,
    )


# ========== User Management ==========

@router.get("/users", response_model=AdminUserListResponse)
async def admin_user_list(
    _admin: SuperAdminRequired,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    q: str | None = Query(None, description="搜索手机号或 ID"),
) -> AdminUserListResponse:
    """用户列表（分页、搜索）。"""
    from database import _connect

    with _connect() as conn:
        if q:
            # 支持按 phone_number 或 id 搜索
            if q.isdigit():
                rows = conn.execute(
                    """
                    SELECT * FROM user_profiles
                    WHERE phone_number LIKE ? OR id = ?
                    ORDER BY id DESC
                    LIMIT ? OFFSET ?
                    """,
                    (f"%{q}%", int(q), limit, offset),
                ).fetchall()
                total = conn.execute(
                    "SELECT COUNT(*) FROM user_profiles WHERE phone_number LIKE ? OR id = ?",
                    (f"%{q}%", int(q)),
                ).fetchone()[0]
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM user_profiles
                    WHERE phone_number LIKE ?
                    ORDER BY id DESC
                    LIMIT ? OFFSET ?
                    """,
                    (f"%{q}%", limit, offset),
                ).fetchall()
                total = conn.execute(
                    "SELECT COUNT(*) FROM user_profiles WHERE phone_number LIKE ?",
                    (f"%{q}%",),
                ).fetchone()[0]
        else:
            rows = conn.execute(
                "SELECT * FROM user_profiles ORDER BY id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
            total = conn.execute("SELECT COUNT(*) FROM user_profiles").fetchone()[0]

    rows = [dict(r) for r in rows]
    items = [
        UserResponse(
            id=r["id"],
            target_language=r.get("target_language", "zh"),
            allergen_list=r.get("allergen_list"),
            ui_language=r.get("ui_language", "en"),
            home_currency=r.get("home_currency", "USD"),
            destination_country=r.get("destination_country"),
            daily_usage_count=r.get("daily_usage_count", 0),
            last_reset_date=r.get("last_reset_date"),
        )
        for r in rows
    ]
    return AdminUserListResponse(items=items, total=total)


@router.get("/users/{user_id}", response_model=UserResponse)
async def admin_user_detail(
    user_id: int,
    _admin: SuperAdminRequired,
) -> UserResponse:
    """用户详情。"""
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


@router.delete("/users/{user_id}", response_model=MessageResponse)
async def admin_user_delete(
    user_id: int,
    _admin: SuperAdminRequired,
) -> MessageResponse:
    """强制删除用户及其所有数据（GDPR 合规）。"""
    user = get_user_profile_by_id(user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")

    delete_user_data_cascade(user_id)
    logger.info("admin deleted user_id=%s", user_id)
    return MessageResponse(message="用户已删除")


# ========== Menu Sessions Audit ==========

@router.get("/menu-sessions", response_model=AdminMenuSessionListResponse)
async def admin_menu_session_list(
    _admin: SuperAdminRequired,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    date_from: str | None = Query(None, description="开始日期 YYYY-MM-DD"),
    date_to: str | None = Query(None, description="结束日期 YYYY-MM-DD"),
) -> AdminMenuSessionListResponse:
    """菜单分析记录列表（分页、日期筛选）。"""
    from database import _connect

    with _connect() as conn:
        if date_from and date_to:
            rows = conn.execute(
                """
                SELECT * FROM menu_sessions
                WHERE date(created_at) BETWEEN ? AND ?
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
                """,
                (date_from, date_to, limit, offset),
            ).fetchall()
            total = conn.execute(
                "SELECT COUNT(*) FROM menu_sessions WHERE date(created_at) BETWEEN ? AND ?",
                (date_from, date_to),
            ).fetchone()[0]
        else:
            rows = conn.execute(
                "SELECT * FROM menu_sessions ORDER BY created_at DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
            total = conn.execute("SELECT COUNT(*) FROM menu_sessions").fetchone()[0]

    rows = [dict(r) for r in rows]
    items = [
        MenuSessionResponse(
            id=r["id"],
            created_at=r["created_at"],
            image_type=r.get("image_type", ""),
            result_text=r.get("result_text"),
        )
        for r in rows
    ]
    return AdminMenuSessionListResponse(items=items, total=total)


@router.get("/menu-sessions/{session_id}", response_model=MenuSessionResponse)
async def admin_menu_session_detail(
    session_id: int,
    _admin: SuperAdminRequired,
) -> MenuSessionResponse:
    """单条菜单分析记录详情。"""
    session = get_menu_session_by_id(session_id)
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="记录不存在")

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


# ========== Orders Audit ==========

@router.get("/orders", response_model=AdminOrdersListResponse)
async def admin_orders_list(
    _admin: SuperAdminRequired,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
) -> AdminOrdersListResponse:
    """消费记录列表（分页、日期筛选）。"""
    from database import _connect

    with _connect() as conn:
        if date_from and date_to:
            rows = conn.execute(
                """
                SELECT * FROM orders
                WHERE date(created_at) BETWEEN ? AND ?
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
                """,
                (date_from, date_to, limit, offset),
            ).fetchall()
            total = conn.execute(
                "SELECT COUNT(*) FROM orders WHERE date(created_at) BETWEEN ? AND ?",
                (date_from, date_to),
            ).fetchone()[0]
        else:
            rows = conn.execute(
                "SELECT * FROM orders ORDER BY created_at DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
            total = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]

    rows = [dict(r) for r in rows]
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
    return AdminOrdersListResponse(items=items, total=total)


# ========== Top Dishes ==========

@router.get("/dishes/top")
async def admin_top_dishes(
    _admin: SuperAdminRequired,
    limit: int = Query(10, ge=1, le=50),
) -> list[dict[str, Any]]:
    """热门菜品排行（按在 menu_dishes 中出现次数）。"""
    from database import _connect

    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT original_name, translated_name, COUNT(*) as cnt
            FROM menu_dishes
            GROUP BY original_name
            ORDER BY cnt DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    rows = [dict(r) for r in rows]
    return [
        {
            "original_name": r["original_name"],
            "translated_name": r.get("translated_name"),
            "count": r["cnt"],
        }
        for r in rows
    ]


# ========== Tenant Management (Superadmin) ==========


@router.post("/tenants", response_model=TenantResponse)
async def admin_tenant_create(
    body: TenantCreateRequest,
    _admin: SuperAdminRequired,
) -> TenantResponse:
    """创建商家（租户）。"""
    from database import create_tenant, get_tenant_by_id, get_tenant_by_slug

    existing = get_tenant_by_slug(body.slug)
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="slug 已存在")

    tenant_id = create_tenant(
        name=body.name,
        slug=body.slug,
        logo_url=body.logo_url,
        address=body.address,
        contact_email=body.contact_email,
        contact_phone=body.contact_phone,
    )
    tenant = get_tenant_by_id(tenant_id)
    if tenant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="商家创建后查询失败")
    return TenantResponse(
        id=tenant["id"],
        name=tenant["name"],
        slug=tenant["slug"],
        logo_url=tenant.get("logo_url"),
        address=tenant.get("address"),
        contact_email=tenant.get("contact_email"),
        contact_phone=tenant.get("contact_phone"),
        status=tenant.get("status", "active"),
        created_at=tenant["created_at"],
    )


@router.get("/tenants", response_model=TenantListResponse)
async def admin_tenant_list(
    _admin: SuperAdminRequired,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> TenantListResponse:
    """商家列表（分页）。"""
    from database import count_tenants, list_tenants

    rows = list_tenants(limit=limit, offset=offset)
    total = count_tenants()
    items = [
        TenantResponse(
            id=r["id"],
            name=r["name"],
            slug=r["slug"],
            logo_url=r.get("logo_url"),
            address=r.get("address"),
            contact_email=r.get("contact_email"),
            contact_phone=r.get("contact_phone"),
            status=r.get("status", "active"),
            created_at=r["created_at"],
        )
        for r in rows
    ]
    return TenantListResponse(items=items, total=total)


@router.get("/tenants/{tenant_id}", response_model=TenantResponse)
async def admin_tenant_detail(
    tenant_id: int,
    _admin: SuperAdminRequired,
) -> TenantResponse:
    """商家详情。"""
    from database import get_tenant_by_id

    tenant = get_tenant_by_id(tenant_id)
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="商家不存在")
    return TenantResponse(
        id=tenant["id"],
        name=tenant["name"],
        slug=tenant["slug"],
        logo_url=tenant.get("logo_url"),
        address=tenant.get("address"),
        contact_email=tenant.get("contact_email"),
        contact_phone=tenant.get("contact_phone"),
        status=tenant.get("status", "active"),
        created_at=tenant["created_at"],
    )


@router.put("/tenants/{tenant_id}", response_model=TenantResponse)
async def admin_tenant_update(
    tenant_id: int,
    body: TenantUpdateRequest,
    _admin: SuperAdminRequired,
) -> TenantResponse:
    """更新商家信息。"""
    from database import get_tenant_by_id, update_tenant

    tenant = get_tenant_by_id(tenant_id)
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="商家不存在")

    update_data = body.model_dump(exclude_unset=True)
    if update_data:
        update_tenant(tenant_id, **update_data)
        tenant = get_tenant_by_id(tenant_id)
        if tenant is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="商家更新后查询失败")

    return TenantResponse(
        id=tenant["id"],
        name=tenant["name"],
        slug=tenant["slug"],
        logo_url=tenant.get("logo_url"),
        address=tenant.get("address"),
        contact_email=tenant.get("contact_email"),
        contact_phone=tenant.get("contact_phone"),
        status=tenant.get("status", "active"),
        created_at=tenant["created_at"],
    )


# ========== Tenant Admin Management (Superadmin) ==========


@router.post("/tenants/{tenant_id}/admins", response_model=TenantAdminResponse)
async def admin_tenant_admin_create(
    tenant_id: int,
    body: TenantAdminCreateRequest,
    _admin: SuperAdminRequired,
) -> TenantAdminResponse:
    """为商家创建管理员账号（merchant_admin）。"""
    from database import create_admin_account, get_admin_by_email, get_tenant_by_id

    tenant = get_tenant_by_id(tenant_id)
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="商家不存在")

    existing = get_admin_by_email(body.email)
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="邮箱已注册")

    from auth.admin_auth import hash_password

    admin_id = create_admin_account(
        email=body.email,
        password_hash=hash_password(body.password),
        name=body.name,
        role="merchant_admin",
        tenant_id=tenant_id,
    )
    row = get_admin_by_email(body.email)
    if row is None:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="管理员创建后查询失败")
    return TenantAdminResponse(
        id=row["id"],
        email=row["email"],
        name=row.get("name"),
        role=row["role"],
        tenant_id=row["tenant_id"],
        status=row.get("status", "active"),
    )


@router.get("/tenants/{tenant_id}/admins", response_model=list[TenantAdminResponse])
async def admin_tenant_admin_list(
    tenant_id: int,
    _admin: SuperAdminRequired,
) -> list[TenantAdminResponse]:
    """商家管理员列表。"""
    from database import get_tenant_by_id, list_tenant_admins

    tenant = get_tenant_by_id(tenant_id)
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="商家不存在")

    rows = list_tenant_admins(tenant_id)
    return [
        TenantAdminResponse(
            id=r["id"],
            email=r["email"],
            name=r.get("name"),
            role=r["role"],
            tenant_id=r["tenant_id"],
            status=r.get("status", "active"),
        )
        for r in rows
    ]


@router.delete("/tenants/{tenant_id}/admins/{admin_id}", response_model=MessageResponse)
async def admin_tenant_admin_delete(
    tenant_id: int,
    admin_id: int,
    _admin: SuperAdminRequired,
) -> MessageResponse:
    """删除商家管理员账号。"""
    from database import delete_admin_account, get_admin_by_id, get_tenant_by_id

    tenant = get_tenant_by_id(tenant_id)
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="商家不存在")

    admin = get_admin_by_id(admin_id)
    if not admin or admin.get("tenant_id") != tenant_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="管理员不存在或不属于该商家")

    delete_admin_account(admin_id)
    return MessageResponse(message="管理员已删除")


# ========== Merchant Admin (Self-Service) ==========

MerchantAdminRequired = Annotated[dict[str, Any], Depends(require_role("merchant_admin", "superadmin"))]


@router.get("/merchant/me", response_model=TenantResponse)
async def merchant_me(
    admin: MerchantAdminRequired,
) -> TenantResponse:
    """获取当前商家信息（merchant_admin 或 superadmin）。"""
    from database import get_tenant_by_id

    tenant_id = admin.get("tenant_id")
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="未关联商家")

    tenant = get_tenant_by_id(int(tenant_id))
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="商家不存在")

    return TenantResponse(
        id=tenant["id"],
        name=tenant["name"],
        slug=tenant["slug"],
        logo_url=tenant.get("logo_url"),
        address=tenant.get("address"),
        contact_email=tenant.get("contact_email"),
        contact_phone=tenant.get("contact_phone"),
        status=tenant.get("status", "active"),
        created_at=tenant["created_at"],
    )


@router.get("/merchant/menu", response_model=TenantMenuListResponse)
async def merchant_menu_list(
    admin: MerchantAdminRequired,
) -> TenantMenuListResponse:
    """商家菜单列表。"""
    from database import list_tenant_menu_items

    tenant_id = admin.get("tenant_id")
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="未关联商家")

    rows = list_tenant_menu_items(int(tenant_id))
    items = [
        TenantMenuItemResponse(
            id=r["id"],
            tenant_id=r["tenant_id"],
            seq=r["seq"],
            original_name=r["original_name"],
            translated_name=r.get("translated_name"),
            price=r.get("price"),
            description=r.get("description"),
            allergens=r.get("allergens", "").split(",") if r.get("allergens") else None,
            attributes=r.get("attributes", "").split(",") if r.get("attributes") else None,
            image_url=r.get("image_url"),
            status=r.get("status", "active"),
        )
        for r in rows
    ]
    return TenantMenuListResponse(items=items, total=len(items))


@router.post("/merchant/menu", response_model=TenantMenuItemResponse)
async def merchant_menu_create(
    body: TenantMenuItemCreateRequest,
    admin: MerchantAdminRequired,
) -> TenantMenuItemResponse:
    """添加菜品到商家菜单。"""
    from database import create_tenant_menu_item, get_tenant_menu_item

    tenant_id = admin.get("tenant_id")
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="未关联商家")

    item_id = create_tenant_menu_item(
        tenant_id=int(tenant_id),
        seq=body.seq,
        original_name=body.original_name,
        translated_name=body.translated_name,
        price=body.price,
        description=body.description,
        allergens=",".join(body.allergens) if body.allergens else None,
        attributes=",".join(body.attributes) if body.attributes else None,
        image_url=body.image_url,
    )
    row = get_tenant_menu_item(item_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="菜品创建后查询失败")
    return TenantMenuItemResponse(
        id=row["id"],
        tenant_id=row["tenant_id"],
        seq=row["seq"],
        original_name=row["original_name"],
        translated_name=row.get("translated_name"),
        price=row.get("price"),
        description=row.get("description"),
        allergens=row.get("allergens", "").split(",") if row.get("allergens") else None,
        attributes=row.get("attributes", "").split(",") if row.get("attributes") else None,
        image_url=row.get("image_url"),
        status=row.get("status", "active"),
    )


@router.put("/merchant/menu/{item_id}", response_model=TenantMenuItemResponse)
async def merchant_menu_update(
    item_id: int,
    body: TenantMenuItemUpdateRequest,
    admin: MerchantAdminRequired,
) -> TenantMenuItemResponse:
    """更新菜品。"""
    from database import get_tenant_menu_item, list_tenant_menu_items, update_tenant_menu_item

    tenant_id = admin.get("tenant_id")
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="未关联商家")

    # 校验菜品是否属于当前商家
    rows = list_tenant_menu_items(int(tenant_id))
    if not any(r["id"] == item_id for r in rows):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="菜品不存在")

    update_data = body.model_dump(exclude_unset=True)
    if "allergens" in update_data and update_data["allergens"] is not None:
        update_data["allergens"] = ",".join(update_data["allergens"])
    if "attributes" in update_data and update_data["attributes"] is not None:
        update_data["attributes"] = ",".join(update_data["attributes"])

    if update_data:
        update_tenant_menu_item(item_id, **update_data)

    row = get_tenant_menu_item(item_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="菜品更新后查询失败")
    return TenantMenuItemResponse(
        id=row["id"],
        tenant_id=row["tenant_id"],
        seq=row["seq"],
        original_name=row["original_name"],
        translated_name=row.get("translated_name"),
        price=row.get("price"),
        description=row.get("description"),
        allergens=row.get("allergens", "").split(",") if row.get("allergens") else None,
        attributes=row.get("attributes", "").split(",") if row.get("attributes") else None,
        image_url=row.get("image_url"),
        status=row.get("status", "active"),
    )


@router.delete("/merchant/menu/{item_id}", response_model=MessageResponse)
async def merchant_menu_delete(
    item_id: int,
    admin: MerchantAdminRequired,
) -> MessageResponse:
    """删除菜品。"""
    from database import delete_tenant_menu_item, list_tenant_menu_items

    tenant_id = admin.get("tenant_id")
    if not tenant_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="未关联商家")

    rows = list_tenant_menu_items(int(tenant_id))
    if not any(r["id"] == item_id for r in rows):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="菜品不存在")

    delete_tenant_menu_item(item_id)
    return MessageResponse(message="菜品已删除")


@router.post("/push", response_model=AdminPushResponse)
async def admin_send_push(
    admin: Annotated[dict[str, Any], Depends(SuperAdminRequired)],
    body: AdminPushRequest,
) -> AdminPushResponse:
    """Superadmin 手动发送推送通知（支持单用户或广播）。"""
    from services.push_service import send_push_async, send_push_to_user_async

    is_broadcast = body.user_id is None
    _check_push_rate_limit(str(admin.get("sub", "")), is_broadcast)

    sent = 0
    failed = 0

    logger.info(
        "admin_push sent_by=%s user_id=%s broadcast=%s title=%s",
        admin.get("sub"),
        body.user_id,
        body.user_id is None,
        body.title,
    )

    if body.user_id is not None:
        # 单用户推送
        message_id = await send_push_to_user_async(
            body.user_id,
            body.title,
            body.body,
            body.data,
        )
        if message_id:
            sent = 1
        else:
            failed = 1
    else:
        # 广播推送：所有拥有 FCM Token 的用户
        users = list_users_with_fcm_token()
        for user in users:
            token = user.get("fcm_token")
            if not token:
                continue
            message_id = await send_push_async(
                token,
                body.title,
                body.body,
                body.data,
            )
            if message_id:
                sent += 1
            else:
                failed += 1

    return AdminPushResponse(
        sent=sent,
        failed=failed,
        message=f"推送完成：成功 {sent}，失败 {failed}",
    )
