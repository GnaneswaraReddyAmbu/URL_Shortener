from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, HttpUrl


class CreateShortUrlRequest(BaseModel):
    url: HttpUrl
    custom_alias: Optional[str] = Field(default=None, min_length=4, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    expires_in_days: Optional[int] = Field(default=None, ge=1, le=3650)


class ShortUrlResponse(BaseModel):
    short_code: str
    short_url: str
    original_url: HttpUrl
    created_at: datetime
    expires_at: Optional[datetime] = None


class UrlDetailsResponse(BaseModel):
    short_code: str
    original_url: HttpUrl
    created_at: datetime
    expires_at: Optional[datetime]
    click_count: int


class AnalyticsResponse(BaseModel):
    short_code: str
    total_clicks: int
    unique_referrers: int
    last_clicked_at: Optional[datetime]

