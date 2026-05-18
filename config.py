"""集中式配置管理：启动时即校验必填环境变量。"""
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    gemini_api_key: str = Field(..., description="Google AI Studio 颁发的 API Key")
    twilio_account_sid: str = Field(..., description="Twilio Console 首页 Account SID")
    twilio_auth_token: str = Field(..., description="Twilio Console 首页 Auth Token")
    twilio_number: str = Field(..., description="Twilio WhatsApp 号，如 whatsapp:+14155238886")

    redis_url: str = Field("redis://localhost:6379", description="arq 使用的 Redis DSN")
    daily_limit: int = Field(20, description="单用户每日图片解析次数上限")
    log_level: str = Field("INFO", description="日志级别")
    db_path: str = Field("profiles.db", description="SQLite 数据库路径")
    gemini_model: str = Field("gemini-3-flash-preview", description="Gemini 模型 ID")

    # Twilio 签名校验在本地调试时可临时关闭；生产环境必须为 True
    validate_twilio_signature: bool = Field(True, description="是否校验 Twilio Webhook 签名")
    public_base_url: str | None = Field(None, description="对外暴露的 base URL，用于签名校验；留空则从请求 URL 推断")

    # 多语言 & 汇率
    supported_languages: list[str] = Field(
        default=[
            "en", "zh", "zh-tw", "ja", "ko",
            "es", "de", "fr", "ru", "it", "pt", "nl", "pl", "sv", "da", "no", "fi", "cs", "hu",
            "el", "tr", "uk", "ar", "he",
            "hi", "vi", "th", "id", "ms", "tl",
        ],
        description="支持的 UI 语言代码列表",
    )
    exchange_rate_api_url: str = Field(
        "https://api.frankfurter.dev/v1/latest",
        description="汇率 API 地址（frankfurter.dev 免费无需 key）",
    )

    # JWT（移动端认证预留，Phase 2 启用）
    jwt_secret: str | None = Field(None, description="JWT 签名密钥")
    jwt_algorithm: str = Field("HS256", description="JWT 算法")
    jwt_access_token_expire_days: int = Field(7, description="Access Token 有效期（天）")


settings = Settings()  # type: ignore[call-arg]
