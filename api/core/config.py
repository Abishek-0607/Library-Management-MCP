"""Core configuration for the Book Library API."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    APP_NAME: str = "Book Library API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # Pagination defaults
    DEFAULT_PAGE_SIZE: int = 20
    MAX_PAGE_SIZE: int = 100

    model_config = {
        "env_file": ".env",
        "case_sensitive": True,
        "extra": "ignore",   # ignore MCP_* and BOOK_API_* vars that belong to other services
    }


settings = Settings()
