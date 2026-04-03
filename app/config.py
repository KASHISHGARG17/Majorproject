from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "AI Mental Health Companion"
    ENVIRONMENT: str = "dev"

    # Vercel serverless filesystems may be read-only; `/tmp` is writable.
    DATABASE_URL: str = "sqlite:////tmp/app.db"

    JWT_SECRET: str = "change-me"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 60 * 24 * 7

    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"  # "lax", "strict", "none"
    COOKIE_NAME: str = "access_token"

    AI_PROVIDER: str = "mock"  # "mock" | "openai"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"

    AI_MAX_TOKENS: int = 300
    AI_TEMPERATURE: float = 0.4


settings = Settings()

