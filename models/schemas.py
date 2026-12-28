"""移动端 API Pydantic Schema。"""

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class LoginRequest(BaseModel):
    provider: Literal["apple", "google", "wechat"] = Field(..., description="OAuth 提供商")
    id_token: str = Field(..., description="Apple / Google 签发的 id_token；微信登录时传 code")


class GuestLoginRequest(BaseModel):
    """匿名设备登录（H5 验证阶段使用，无需手机号/第三方账号）。"""

    device_id: str = Field(..., min_length=16, max_length=128, description="客户端生成的设备指纹（UUID）")
    ui_language: str = Field("zh", max_length=10)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = Field(default=604800, description="Access Token 有效期（秒），默认 7 天")


class UserResponse(BaseModel):
    id: int
    target_language: str
    allergen_list: str | None = None
    ui_language: str = "en"
    home_currency: str = "USD"
    destination_country: str | None = None
    daily_usage_count: int = 0
    last_reset_date: str | None = None


class AnalyzeResponse(BaseModel):
    task_id: str = Field(..., description="异步分析任务 ID")
    status: Literal["queued", "processing", "completed", "failed"] = "queued"


class TaskStatusResponse(BaseModel):
    task_id: str
    status: Literal["queued", "processing", "completed", "failed"]
    result: str | None = None
    session_id: int | None = None
    report: dict[str, Any] | None = Field(
        default=None,
        description="结构化报告（ai_engine.VisualReport 的 JSON dump），供 H5/小程序原生渲染",
    )


class MenuDishResponse(BaseModel):
    seq: int
    original_number: str | None = None
    original_name: str
    translated_name: str
    safety: str
    attributes: list[str] | None = None
    allergens: list[str] | None = None


class MenuSessionResponse(BaseModel):
    id: int
    created_at: str
    image_type: str
    result_text: str | None = None
    dishes: list[MenuDishResponse] | None = None
    report: dict[str, Any] | None = None


class MenuHistoryResponse(BaseModel):
    sessions: list[MenuSessionResponse]
    total: int


class BindPhoneRequest(BaseModel):
    phone_number: str = Field(..., description="手机号，E.164 格式，如 +86138xxxxxxxx")


class VerifyCodeRequest(BaseModel):
    phone_number: str = Field(..., description="手机号，E.164 格式")
    code: str = Field(..., description="6 位验证码")


class FcmTokenRequest(BaseModel):
    fcm_token: str = Field(..., description="Firebase Cloud Messaging 设备 Token")
    platform: Literal["ios", "android"] = Field(..., description="设备平台")


class MessageResponse(BaseModel):
    message: str


# ========== P1: User Profile ==========


class UserProfileUpdateRequest(BaseModel):
    target_language: str | None = Field(None, max_length=10)
    allergen_list: str | None = Field(None, max_length=200)
    ui_language: str | None = Field(None, max_length=10)
    home_currency: str | None = Field(None, max_length=10)
    destination_country: str | None = Field(None, max_length=50)
    disliked_ingredients: str | None = Field(None, max_length=200)
    liked_flavors: str | None = Field(None, max_length=200)


# ========== P2: Dish Interactions ==========


class PhraseBlockResponse(BaseModel):
    local_text: str = ""
    transliteration: str = ""
    english_text: str = ""
    user_text: str = ""


class PhraseItemResponse(PhraseBlockResponse):
    original_name: str = ""


class BatchOrderPhraseRequest(BaseModel):
    seqs: list[int]


class OrderPhraseResponse(BaseModel):
    phrase_text: str
    local_language_code: str | None = None
    local_language_name: str | None = None
    user_language_code: str | None = None
    user_language_name: str | None = None
    items: list[PhraseItemResponse] | None = None
    allergy_card: PhraseBlockResponse | None = None


class DishLoreResponse(BaseModel):
    lore_text: str


class FavoriteResponse(BaseModel):
    id: int
    dish_id: int
    original_name: str
    translated_name: str | None = None
    note: str | None = None
    created_at: str


class FavoritesListResponse(BaseModel):
    items: list[FavoriteResponse]
    total: int


class UploadSignatureResponse(BaseModel):
    signature: str
    timestamp: int
    api_key: str | None = None
    cloud_name: str | None = None
    upload_preset: str | None = None


# ========== Admin Dashboard ==========


class AdminLoginRequest(BaseModel):
    email: str
    password: str


class AdminTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class AdminResponse(BaseModel):
    id: int
    email: str
    name: str | None = None
    role: str
    tenant_id: int | None = None


class DashboardStatsResponse(BaseModel):
    total_users: int
    today_new_users: int
    today_active_users: int
    today_menu_analyses: int
    total_menu_sessions: int
    total_orders_recorded: int
    top_destination_countries: list[dict] = []
    top_allergens: list[dict] = []


class AdminUserListResponse(BaseModel):
    items: list[UserResponse]
    total: int


class AdminMenuSessionListResponse(BaseModel):
    items: list[MenuSessionResponse]
    total: int


class OrderCreateRequest(BaseModel):
    dish_name: str
    restaurant_name: str | None = None
    price_original: str | None = None
    price_converted: str | None = None
    currency: str | None = None
    note: str | None = None


class OrderResponse(BaseModel):
    id: int
    dish_name: str
    restaurant_name: str | None = None
    price_original: str | None = None
    price_converted: str | None = None
    currency: str | None = None
    created_at: str
    note: str | None = None


class OrdersListResponse(BaseModel):
    items: list[OrderResponse]
    total: int


class AdminOrdersListResponse(BaseModel):
    items: list[OrderResponse]
    total: int


# ========== Phase 2: Tenant / Merchant ==========


class TenantCreateRequest(BaseModel):
    name: str
    slug: str = Field(..., description="URL 标识，如 'bali-cafe'")
    logo_url: str | None = None
    address: str | None = None
    contact_email: str | None = None
    contact_phone: str | None = None


class TenantUpdateRequest(BaseModel):
    name: str | None = None
    slug: str | None = None
    logo_url: str | None = None
    address: str | None = None
    contact_email: str | None = None
    contact_phone: str | None = None
    status: Literal["active", "inactive"] | None = None


class TenantResponse(BaseModel):
    id: int
    name: str
    slug: str
    logo_url: str | None = None
    address: str | None = None
    contact_email: str | None = None
    contact_phone: str | None = None
    status: str
    created_at: str


class TenantListResponse(BaseModel):
    items: list[TenantResponse]
    total: int


class TenantAdminCreateRequest(BaseModel):
    email: str
    password: str
    name: str | None = None


class TenantAdminResponse(BaseModel):
    id: int
    email: str
    name: str | None = None
    role: str
    tenant_id: int
    status: str


class TenantMenuItemCreateRequest(BaseModel):
    seq: int = 0
    original_name: str
    translated_name: str | None = None
    price: str | None = None
    description: str | None = None
    allergens: list[str] | None = None
    attributes: list[str] | None = None
    image_url: str | None = None


class TenantMenuItemUpdateRequest(BaseModel):
    seq: int | None = None
    original_name: str | None = None
    translated_name: str | None = None
    price: str | None = None
    description: str | None = None
    allergens: list[str] | None = None
    attributes: list[str] | None = None
    image_url: str | None = None
    status: Literal["active", "inactive"] | None = None


class TenantMenuItemResponse(BaseModel):
    id: int
    tenant_id: int
    seq: int
    original_name: str
    translated_name: str | None = None
    price: str | None = None
    description: str | None = None
    allergens: list[str] | None = None
    attributes: list[str] | None = None
    image_url: str | None = None
    status: str


class TenantMenuListResponse(BaseModel):
    items: list[TenantMenuItemResponse]
    total: int


# ========== Push Notifications (Admin) ==========


class AdminPushRequest(BaseModel):
    title: str = Field(..., max_length=100, description="通知标题")
    body: str = Field(..., max_length=500, description="通知正文")
    user_id: int | None = Field(None, description="目标用户 ID，留空则广播给所有在线设备")
    data: dict[str, str] | None = Field(None, description="自定义数据载荷，只允许 screen 和 session_id 键")

    @model_validator(mode="after")
    def _check_data_keys(self):
        if self.data and not set(self.data.keys()).issubset({"screen", "session_id"}):
            raise ValueError("data 只允许包含 screen 和 session_id 键")
        return self


class AdminPushResponse(BaseModel):
    sent: int
    failed: int
    message: str
