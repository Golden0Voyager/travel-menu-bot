"""移动端 API Pydantic Schema。"""
from typing import Literal

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    provider: Literal["apple", "google"] = Field(..., description="OAuth 提供商")
    id_token: str = Field(..., description="Apple / Google 签发的 id_token")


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


class MenuHistoryResponse(BaseModel):
    sessions: list[MenuSessionResponse]
    total: int
