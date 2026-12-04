"""Configurações centralizadas da aplicação (carregadas de variáveis de ambiente / .env)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"
ARTIFACTS_DIR = MODELS_DIR / "artifacts"


def _parse_api_keys(raw: str) -> dict[str, str]:
    """Converte 'cliente1:chave1,cliente2:chave2' em {chave: cliente}."""
    mapping: dict[str, str] = {}
    for entry in raw.split(","):
        entry = entry.strip()
        if not entry:
            continue
        if ":" in entry:
            client, key = entry.split(":", 1)
            mapping[key.strip()] = client.strip()
        else:
            mapping[entry] = "default-client"
    return mapping


@dataclass
class Settings:
    app_env: str = field(default_factory=lambda: os.getenv("APP_ENV", "development"))
    api_host: str = field(default_factory=lambda: os.getenv("API_HOST", "0.0.0.0"))
    api_port: int = field(default_factory=lambda: int(os.getenv("API_PORT", "8000")))

    api_keys: dict[str, str] = field(
        default_factory=lambda: _parse_api_keys(
            os.getenv(
                "API_KEYS",
                "dev-client:intelliway-dev-key-2026,rpa-bot:intelliway-rpa-key-2026,frontend:intelliway-ui-key-2026",
            )
        )
    )

    max_text_length: int = field(default_factory=lambda: int(os.getenv("MAX_TEXT_LENGTH", "100000")))
    max_file_size_mb: int = field(default_factory=lambda: int(os.getenv("MAX_FILE_SIZE_MB", "10")))
    rate_limit_per_minute: int = field(default_factory=lambda: int(os.getenv("RATE_LIMIT_PER_MINUTE", "120")))

    threshold_review: float = field(default_factory=lambda: float(os.getenv("THRESHOLD_REVIEW", "0.35")))
    threshold_block: float = field(default_factory=lambda: float(os.getenv("THRESHOLD_BLOCK", "0.70")))

    engine_mode: str = field(default_factory=lambda: os.getenv("ENGINE_MODE", "hybrid"))
    model_version: str = field(default_factory=lambda: os.getenv("MODEL_VERSION", "v0.2.0-hybrid"))

    database_url: str = field(
        default_factory=lambda: os.getenv("DATABASE_URL", f"sqlite:///{(DATA_DIR / 'events.db').as_posix()}")
    )

    tesseract_cmd: str = field(default_factory=lambda: os.getenv("TESSERACT_CMD", ""))
    ocr_lang: str = field(default_factory=lambda: os.getenv("OCR_LANG", "por+eng"))


settings = Settings()
