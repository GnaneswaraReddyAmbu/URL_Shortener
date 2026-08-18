from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from url_shortener.database import Database


@dataclass
class UrlRecord:
    short_code: str
    original_url: str
    created_at: datetime
    expires_at: Optional[datetime]


class UrlRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def insert_url(self, short_code: str, original_url: str, created_at: datetime, expires_at: Optional[datetime]) -> bool:
        with self.db.connection() as conn:
            try:
                conn.execute(
                    "INSERT INTO urls (short_code, original_url, created_at, expires_at) VALUES (?, ?, ?, ?)",
                    (short_code, original_url, created_at.isoformat(), expires_at.isoformat() if expires_at else None),
                )
                return True
            except Exception:
                return False

    def get_url(self, short_code: str) -> Optional[UrlRecord]:
        with self.db.connection() as conn:
            row = conn.execute("SELECT short_code, original_url, created_at, expires_at FROM urls WHERE short_code = ?", (short_code,)).fetchone()
        if not row:
            return None
        return UrlRecord(
            short_code=row["short_code"],
            original_url=row["original_url"],
            created_at=datetime.fromisoformat(row["created_at"]),
            expires_at=datetime.fromisoformat(row["expires_at"]) if row["expires_at"] else None,
        )

    def click_count(self, short_code: str) -> int:
        with self.db.connection() as conn:
            row = conn.execute("SELECT COUNT(*) AS c FROM clicks WHERE short_code = ?", (short_code,)).fetchone()
        return int(row["c"]) if row else 0

    def record_click(self, short_code: str, referrer: Optional[str], user_agent: Optional[str], clicked_at: datetime) -> None:
        with self.db.connection() as conn:
            conn.execute(
                "INSERT INTO clicks (short_code, clicked_at, referrer, user_agent) VALUES (?, ?, ?, ?)",
                (short_code, clicked_at.isoformat(), referrer, user_agent),
            )

    def analytics(self, short_code: str) -> tuple[int, int, Optional[datetime]]:
        with self.db.connection() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS total_clicks,
                       COUNT(DISTINCT referrer) AS unique_referrers,
                       MAX(clicked_at) AS last_clicked_at
                FROM clicks
                WHERE short_code = ?
                """,
                (short_code,),
            ).fetchone()
        if not row:
            return 0, 0, None
        last = datetime.fromisoformat(row["last_clicked_at"]) if row["last_clicked_at"] else None
        return int(row["total_clicks"]), int(row["unique_referrers"]), last

    def get_or_store_idempotency(self, key: str, request_hash: str, short_code: Optional[str] = None) -> Optional[str]:
        with self.db.connection() as conn:
            existing = conn.execute(
                "SELECT request_hash, short_code FROM idempotency_keys WHERE key = ?",
                (key,),
            ).fetchone()
            if existing:
                if existing["request_hash"] != request_hash:
                    raise ValueError("Idempotency key was reused with a different request payload")
                return str(existing["short_code"])
            if short_code:
                conn.execute(
                    "INSERT INTO idempotency_keys (key, request_hash, short_code, created_at) VALUES (?, ?, ?, ?)",
                    (key, request_hash, short_code, self.db.utc_now_iso()),
                )
        return None

