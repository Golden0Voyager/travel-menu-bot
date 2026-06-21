"""C 端公开 API 路由（无需认证）。

用于扫码查看商家菜单等场景。
"""

from fastapi import APIRouter, HTTPException, status

from database import get_tenant_by_slug, list_tenant_menu_items
from models.schemas import TenantMenuItemResponse, TenantMenuListResponse, TenantResponse

router = APIRouter(prefix="/api/v1")


@router.get("/tenants/{slug}", response_model=TenantResponse)
async def public_tenant_detail(slug: str) -> TenantResponse:
    """获取商家基本信息（公开）。"""
    tenant = get_tenant_by_slug(slug)
    if not tenant or tenant.get("status") != "active":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="商家不存在或未激活")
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


@router.get("/tenants/{slug}/menu", response_model=TenantMenuListResponse)
async def public_tenant_menu(slug: str) -> TenantMenuListResponse:
    """获取商家公开菜单（只返回 active 状态菜品）。"""
    tenant = get_tenant_by_slug(slug)
    if not tenant or tenant.get("status") != "active":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="商家不存在或未激活")

    rows = list_tenant_menu_items(tenant["id"], status="active")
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
