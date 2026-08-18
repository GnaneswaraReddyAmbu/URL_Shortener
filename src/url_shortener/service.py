from __future__ import annotations

import hashlib
import secrets
import string
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

from url_shortener.config import Settings
from url_shortener.repository import UrlRecord, UrlRepository


class UrlCreationError(RuntimeError):
    pass


@dataclass
class UrlService:
    repository: UrlRepository
    settings: Settings

    def _generate_short_code(self) -> str:
        alphabet = string.ascii_letters + string.digits
        return "".join(secrets.choice(alphabet) for _ in range(self.settings.code_length))

    def _to_utc(self, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value
        return value.astimezone(timezone.utc).replace(tzinfo=None)

    def create_short_url(
        self,
        original_url: str,
        custom_alias: Optional[str],
        expires_in_days: Optional[int],
        idempotency_key: Optional[str],
    ) -> UrlRecord:
        request_hash = hashlib.sha256(f"{original_url}|{custom_alias}|{expires_in_days}".encode("utf-8")).hexdigest()
        if idempotency_key:
            existing_code = self.repository.get_or_store_idempotency(idempotency_key, request_hash)
            if existing_code:
                existing = self.repository.get_url(existing_code)
                if existing:
                    return existing

        created_at = datetime.utcnow().replace(microsecond=0)
        expires_at = created_at + timedelta(days=expires_in_days) if expires_in_days else None

        for _ in range(self.settings.max_create_retries):
            short_code = custom_alias or self._generate_short_code()
            inserted = self.repository.insert_url(short_code, original_url, created_at, expires_at)
            if inserted:
                if idempotency_key:
                    self.repository.get_or_store_idempotency(idempotency_key, request_hash, short_code=short_code)
                return UrlRecord(short_code=short_code, original_url=original_url, created_at=created_at, expires_at=expires_at)
            if custom_alias:
                break

        raise UrlCreationError("Failed to create short URL due to alias collision or retry exhaustion")

    def resolve(self, short_code: str) -> Optional[UrlRecord]:
        record = self.repository.get_url(short_code)
        if not record:
            return None
        if record.expires_at and self._to_utc(record.expires_at) < datetime.utcnow():
            return None
        return record

    def register_click(self, short_code: str, referrer: Optional[str], user_agent: Optional[str]) -> None:
        self.repository.record_click(short_code, referrer, user_agent, datetime.utcnow().replace(microsecond=0))

