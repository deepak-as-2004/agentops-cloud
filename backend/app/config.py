import os
import json
from functools import lru_cache
from pydantic_settings import BaseSettings
from pydantic import Field, AliasChoices, field_validator, model_validator


INSECURE_SECRETS = {
    "dev-secret-key-change-in-production",
    "secret",
    "changeme",
    "default",
    "password",
    "jwt-secret",
    "supersecret",
    "12345678",
    "admin",
    "test-secret",
    "your_jwt_secret_here",
}


class Settings(BaseSettings):
    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }

    # Environment & App Mode
    ENVIRONMENT: str = Field(default="development", validation_alias=AliasChoices("ENVIRONMENT", "APP_ENV"))
    APP_NAME: str = Field(default="AgentOps Cloud", validation_alias=AliasChoices("APP_NAME", "PROJECT_NAME"))
    DEBUG: bool = Field(default=False, validation_alias=AliasChoices("DEBUG", "APP_DEBUG"))
    HOST: str = Field(default="0.0.0.0", validation_alias=AliasChoices("HOST", "APP_HOST"))
    PORT: int = Field(default=8000, validation_alias=AliasChoices("PORT", "APP_PORT"))
    ENABLE_DOCS: bool = Field(default=True, description="Enable /docs and /redoc OpenAPI documentation")

    # Database
    DATABASE_URL: str = Field(
        default="postgresql+psycopg://agentops:local_dev_password@127.0.0.1:5433/agentops_db",
        validation_alias=AliasChoices("DATABASE_URL", "POSTGRES_URL"),
    )
    DB_POOL_SIZE: int = Field(default=5, description="Database connection pool size")
    DB_MAX_OVERFLOW: int = Field(default=5, description="Database connection pool max overflow")
    DB_POOL_TIMEOUT: int = Field(default=30, description="Database connection pool timeout in seconds")
    DB_SSL_REQUIRE: bool = Field(default=False, description="Require SSL for database connection")

    # Redis Cache & Background Jobs
    REDIS_URL: str = Field(default="redis://127.0.0.1:6379/0", validation_alias=AliasChoices("REDIS_URL", "UPSTASH_REDIS_URL"))

    # Authentication & JWT
    SECRET_KEY: str = Field(
        default="dev-secret-key-change-in-production",
        validation_alias=AliasChoices("SECRET_KEY", "JWT_SECRET_KEY"),
    )
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # AI Models (Google Gemini)
    GOOGLE_API_KEY: str = Field(default="", validation_alias=AliasChoices("GOOGLE_API_KEY", "GEMINI_API_KEY"))
    DEFAULT_MODEL: str = "gemini-3.6-flash"

    # CORS & Security
    CORS_ORIGINS: list[str] = Field(default=["http://localhost:3000", "http://localhost:5173"])
    MAX_REQUEST_BODY_BYTES: int = Field(default=15 * 1024 * 1024, description="Global request body size limit in bytes (15MB)")
    MAX_UPLOAD_SIZE_MB: int = Field(default=10, description="Maximum upload file size in megabytes")
    RATE_LIMIT_ENABLED: bool = Field(default=True, description="Enable API rate limiting")
    ENABLE_DEMO_SEED: bool = Field(default=False, description="Whether demo seed credentials can be initialized")

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, v: str) -> str:
        """Ensure cloud provider URLs (postgres:// or postgresql://) use postgresql+psycopg driver."""
        if isinstance(v, str):
            v_stripped = v.strip()
            if v_stripped.startswith("postgres://"):
                return "postgresql+psycopg://" + v_stripped[len("postgres://"):]
            elif v_stripped.startswith("postgresql://") and not v_stripped.startswith("postgresql+"):
                return "postgresql+psycopg://" + v_stripped[len("postgresql://"):]
            return v_stripped
        return v

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: any) -> list[str]:
        """Support comma-separated strings or JSON arrays for CORS_ORIGINS."""
        if isinstance(v, str):
            v_stripped = v.strip()
            if v_stripped.startswith("[") and v_stripped.endswith("]"):
                try:
                    parsed = json.loads(v_stripped)
                    if isinstance(parsed, list):
                        return [str(item).strip() for item in parsed if str(item).strip()]
                except Exception:
                    pass
            return [origin.strip() for origin in v_stripped.split(",") if origin.strip()]
        return v

    @model_validator(mode="after")
    def validate_production_hardening(self) -> "Settings":
        """Enforce strict production security controls at application startup."""
        env = (self.ENVIRONMENT or "development").strip().lower()
        is_prod = env in ("production", "prod")

        if is_prod:
            # 1. Reject missing or insecure JWT SECRET_KEY
            secret = self.SECRET_KEY.strip()
            if secret in INSECURE_SECRETS or len(secret) < 32:
                raise ValueError(
                    "CRITICAL PRODUCTION SECURITY ERROR: In production mode, SECRET_KEY must be a cryptographically "
                    "secure random string of at least 32 characters. Do not use default or placeholder keys."
                )

            # 2. Forbid wildcard '*' in CORS_ORIGINS
            if "*" in self.CORS_ORIGINS:
                raise ValueError(
                    "CRITICAL PRODUCTION SECURITY ERROR: Wildcard '*' is strictly forbidden in CORS_ORIGINS "
                    "when credentials are enabled. Configure explicit trusted frontend origins."
                )

            # 3. Forbid DEBUG in production
            if self.DEBUG:
                raise ValueError(
                    "CRITICAL PRODUCTION SECURITY ERROR: DEBUG mode must be disabled in production."
                )

        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
