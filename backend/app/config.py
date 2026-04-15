from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql+asyncpg://ledger_app:ledger_app_secret@localhost:5432/ledger_db"
    DATABASE_URL_SYNC: str = "postgresql://ledger_app:ledger_app_secret@localhost:5432/ledger_db"
    ADMIN_DATABASE_URL: str = (
        "postgresql+asyncpg://ledger_admin:ledger_secret@localhost:5432/ledger_db"
    )

    # Auth
    SECRET_KEY: str = "change-me-in-production-use-a-real-secret"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    ALGORITHM: str = "HS256"

    # AI
    AI_API_KEY: str = ""

    # CORS
    CORS_ORIGINS: list[str] = ["http://localhost:3000"]

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
