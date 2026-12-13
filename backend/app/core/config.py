from functools import lru_cache
from typing import Literal
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)
    database_url: str
    jwt_secret: str = Field(min_length=32)
    jwt_access_token_expire_minutes: int = Field(default=10, ge=1, le=30)
    jwt_refresh_token_expire_days: int = Field(default=30, ge=1, le=90)
    frontend_url: str = "http://localhost:3000"
    app_env: Literal["development","test","production"] = "development"
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_username: str = ""
    smtp_password: str = ""
    email_from: str = "accounts@campus.test"
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:3000/api/v1/auth/google/callback"

    @model_validator(mode="after")
    def production(self):
        if self.app_env == "production" and ("development" in self.jwt_secret or not self.frontend_url.startswith("https://")):
            raise ValueError("Production requires a unique secret and HTTPS frontend")
        if self.app_env == "production" and ("replace-with" in self.jwt_secret or self.jwt_secret.startswith("test-")):
            raise ValueError("Production requires a non-placeholder JWT secret")
        if self.app_env == "test":
            from app.core.testing import require_test_database
            try:
                require_test_database(self.database_url)
            except RuntimeError as exc:
                raise ValueError(str(exc)) from None
        return self

@lru_cache
def settings():
    return Settings()
