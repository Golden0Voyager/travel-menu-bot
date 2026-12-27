"""集中式配置管理：启动时即校验必填环境变量。"""

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    gemini_api_key: str | None = Field(None, description="Google AI Studio 颁发的 API Key（使用 Gemini 后端时必填）")
    twilio_account_sid: str = Field(..., description="Twilio Console 首页 Account SID")
    twilio_auth_token: str = Field(..., description="Twilio Console 首页 Auth Token")
    twilio_number: str = Field(..., description="Twilio WhatsApp 号，如 whatsapp:+14155238886")

    redis_url: str = Field("redis://localhost:6379", description="arq 使用的 Redis DSN")
    daily_limit: int = Field(20, description="单用户每日图片解析次数上限")
    log_level: str = Field("INFO", description="日志级别")
    db_path: str = Field("profiles.db", description="SQLite 数据库路径")
    gemini_model: str = Field("gemini-3-flash-preview", description="Gemini 模型 ID")

    # 可选视觉后端：gemini（默认）| modelscope | sensenova（OpenAI 兼容端点）
    vision_provider: str = Field("gemini", description="视觉模型后端：gemini、modelscope 或 sensenova")
    modelscope_api_key: str | None = Field(None, description="ModelScope API Token（环境变量）")
    modelscope_base_url: str = Field(
        "https://api-inference.modelscope.cn/v1", description="ModelScope OpenAI 兼容端点"
    )
    modelscope_model: str = Field(
        "deepseek-ai/DeepSeek-V4.1-Flash-1214", description="ModelScope 视觉模型 ID"
    )
    modelscope_enable_thinking: bool = Field(
        True, description="ModelScope 视觉请求默认是否开启思考链（True=默认完整思考模式）"
    )
    modelscope_request_timeout: float = Field(50.0, description="ModelScope 单次 HTTP 请求超时秒数")
    sensenova_api_key: str | None = Field(None, description="商汤 SenseNova API Key（环境变量）")
    sensenova_base_url: str = Field(
        "https://token.sensenova.cn/v1", description="商汤 SenseNova OpenAI 兼容端点"
    )
    sensenova_model: str = Field("sensenova-6.9-flash", description="商汤 SenseNova 默认视觉模型 ID")
    sensenova_max_tokens: int = Field(32768, description="商汤视觉/对话默认 max_tokens")

    # Twilio 签名校验在本地调试时可临时关闭；生产环境必须为 True
    validate_twilio_signature: bool = Field(True, description="是否校验 Twilio Webhook 签名")
    public_base_url: str | None = Field(None, description="对外暴露的 base URL，用于签名校验；留空则从请求 URL 推断")

    # 多语言 & 汇率
    supported_languages: list[str] = Field(
        default=[
            "en",
            "zh",
            "zh-tw",
            "ja",
            "ko",
            "es",
            "de",
            "fr",
            "ru",
            "it",
            "pt",
            "nl",
            "pl",
            "sv",
            "da",
            "no",
            "fi",
            "cs",
            "hu",
            "el",
            "tr",
            "uk",
            "ar",
            "he",
            "hi",
            "vi",
            "th",
            "id",
            "ms",
            "tl",
        ],
        description="支持的 UI 语言代码列表",
    )
    exchange_rate_api_url: str = Field(
        "https://api.frankfurter.dev/v1/latest",
        description="汇率 API 地址（frankfurter.dev 免费无需 key）",
    )

    # JWT（移动端认证，Phase 2 启用）
    jwt_secret: str | None = Field(None, description="JWT 签名密钥（HS256）")
    jwt_algorithm: str = Field("HS256", description="JWT 算法")
    jwt_access_token_expire_days: int = Field(7, description="Access Token 有效期（天）")
    jwt_audience: str = Field("travel-menu", description="JWT aud 声明")
    jwt_issuer: str = Field("tmb-api", description="JWT iss 声明")
    jwt_refresh_token_expire_days: int = Field(30, description="Refresh Token 有效期（天）")

    # OAuth（Apple / Google / WeChat Sign-In）
    apple_bundle_id: str | None = Field(None, description="Apple Bundle ID，用于验证 id_token")
    google_client_id: str | None = Field(None, description="Google OAuth Client ID，用于验证 id_token")
    wechat_app_id: str | None = Field(None, description="微信开放平台移动应用 AppID")
    wechat_app_secret: str | None = Field(None, description="微信开放平台移动应用 AppSecret")

    # Twilio Verify（手机号绑定，Phase 5 启用）
    twilio_verify_service_sid: str | None = Field(None, description="Twilio Verify Service SID，如 VAxxx")

    # Cloudinary（图片云存储，Flutter 图片持久化）
    cloudinary_cloud_name: str | None = Field(None, description="Cloudinary Cloud Name")
    cloudinary_api_key: str | None = Field(None, description="Cloudinary API Key")
    cloudinary_api_secret: str | None = Field(None, description="Cloudinary API Secret（仅后端使用）")
    cloudinary_upload_preset: str | None = Field(None, description="Cloudinary Upload Preset（Signed 模式）")

    # 管理后台（Admin Dashboard）
    admin_jwt_secret: str | None = Field(None, description="管理员后台 JWT 密钥（可与 JWT_SECRET 相同）")
    admin_jwt_expire_hours: int = Field(24, description="Admin Token 有效期（小时）")
    admin_default_email: str | None = Field(None, description="种子超级管理员邮箱")
    admin_default_password: str | None = Field(None, description="种子超级管理员密码（仅首次初始化用）")

    # CORS 白名单（生产环境必须配置）
    cors_origins: str | None = Field(
        None, description="CORS 白名单，逗号分隔，如 https://app.example.com,https://admin.example.com"
    )

    # Firebase Cloud Messaging（推送通知，Phase 6）
    firebase_project_id: str | None = Field(None, description="Firebase Project ID")
    firebase_service_account_path: str | None = Field(None, description="Firebase Admin SDK Service Account JSON 路径")

    @model_validator(mode="after")
    def _check_secrets(self):
        if self.admin_jwt_secret and self.admin_jwt_secret == self.jwt_secret:
            raise ValueError("ADMIN_JWT_SECRET must differ from JWT_SECRET")
        return self


settings = Settings()  # type: ignore[call-arg]
