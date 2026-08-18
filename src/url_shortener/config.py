from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    base_url: str = "http://localhost:8000"
    database_path: Path = Path("./url_shortener.db")
    code_length: int = 7
    max_create_retries: int = 5


settings = Settings()

