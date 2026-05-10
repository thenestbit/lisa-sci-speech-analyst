from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# Загружаем backend/.env до чтения переменных (uvicorn сам по себе .env не подхватывает).
_backend_dir = Path(__file__).resolve().parent.parent
load_dotenv(_backend_dir / ".env")


@dataclass(frozen=True)
class Settings:
    gigachat_credentials: str = os.getenv("GIGACHAT_CREDENTIALS", "").strip()
    gigachat_scope: str = os.getenv("GIGACHAT_SCOPE", "GIGACHAT_API_PERS").strip()
    gigachat_model: str = os.getenv("GIGACHAT_MODEL", "GigaChat-2").strip()
    gigachat_verify_ssl: bool = os.getenv("GIGACHAT_VERIFY_SSL", "false").lower() in {
        "1",
        "true",
        "yes",
    }
    request_timeout_seconds: int = int(os.getenv("REQUEST_TIMEOUT_SECONDS", "60"))
    max_tokens: int = int(os.getenv("MAX_TOKENS", "6000"))
    max_chars_per_chunk: int = int(os.getenv("MAX_CHARS_PER_CHUNK", "12000"))
    frontend_origin: str = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")


settings = Settings()
