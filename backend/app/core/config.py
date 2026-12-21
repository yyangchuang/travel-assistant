from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """全部配置来自环境变量或 backend/.env，默认值保证「无库无 Key」也能启动。"""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "travel-assistant-api"
    app_version: str = "0.1.0"
    env: str = "dev"
    debug: bool = True
    api_prefix: str = "/api"
    cors_origins: str = "*"

    database_url: str | None = None
    db_echo: bool = False
    db_pool_size: int = 5
    db_max_overflow: int = 5

    deepseek_api_key: str | None = None
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-chat"
    llm_temperature: float = 0.3
    llm_timeout: float = 60.0
    llm_max_retries: int = 2

    weather_api_key: str | None = None
    # 和风天气 2024 后新账号必须用专属 API Host（形如 abcxyz.re.qweatherapi.com），留空则回退旧域名
    weather_api_host: str | None = None
    weather_base_url: str = "https://devapi.qweather.com/v7"
    weather_timeout: float = 8.0

    # 同时兼容 WX_APPID 与 WECHAT_APPID 两种写法
    wechat_appid: str | None = Field(
        default=None, validation_alias=AliasChoices("WX_APPID", "WECHAT_APPID")
    )
    wechat_secret: str | None = Field(
        default=None, validation_alias=AliasChoices("WX_SECRET", "WECHAT_SECRET")
    )
    wechat_timeout: float = 8.0

    # 登录凭证签名密钥：生产必须通过 JWT_SECRET 覆盖默认值
    jwt_secret: str = "dev-insecure-secret-change-me"
    jwt_ttl_hours: int = 168

    agent_max_revisions: int = 1
    agent_default_people: int = 2

    @property
    def cors_origin_list(self) -> list[str]:
        raw = self.cors_origins.strip()
        if raw in ("", "*"):
            return ["*"]
        return [item.strip() for item in raw.split(",") if item.strip()]

    @property
    def db_enabled(self) -> bool:
        return bool(self.database_url)

    @property
    def llm_enabled(self) -> bool:
        return bool(self.deepseek_api_key)

    @property
    def wechat_enabled(self) -> bool:
        return bool(self.wechat_appid and self.wechat_secret)

    @property
    def psycopg_dsn(self) -> str | None:
        """LangGraph 的 Postgres checkpointer 走 psycopg，需要去掉 +asyncpg。"""
        if not self.database_url:
            return None
        return self.database_url.replace("postgresql+asyncpg://", "postgresql://")


@lru_cache
def get_settings() -> Settings:
    return Settings()