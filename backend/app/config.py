from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for Meridian Tower FastAPI backend."""

    database_url: str = "sqlite:///./meridian_local.db"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    openai_api_key: str = ""
    gemini_api_key: str = ""
    mistral_api_key: str = ""
    nvidia_api_key: str = ""
    nvidia_model: str = "nvidia/nemotron-3.5-lightning-30b-a3b"
    openweather_api_key: str = ""
    slack_webhook_url: str = ""
    slack_po_webhook_url: str = ""
    auth_secret_key: str = "meridian-eu-control-tower-dev-secret"
    auth_token_expire_hours: int = 24

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
