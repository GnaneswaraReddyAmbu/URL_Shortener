from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import RedirectResponse

from url_shortener.config import Settings, settings
from url_shortener.database import Database
from url_shortener.repository import UrlRepository
from url_shortener.schemas import AnalyticsResponse, CreateShortUrlRequest, ShortUrlResponse, UrlDetailsResponse
from url_shortener.service import UrlCreationError, UrlService

@dataclass
class AppState:
    service: UrlService
    repository: UrlRepository
    settings: Settings


def create_app(app_settings: Optional[Settings] = None, database_path: Optional[Path] = None) -> FastAPI:
    active_settings = app_settings or settings
    db = Database(database_path or active_settings.database_path)
    repository = UrlRepository(db)
    service = UrlService(repository=repository, settings=active_settings)

    fastapi_app = FastAPI(title="Agentic URL Shortener", version="0.1.0")
    fastapi_app.state.app_state = AppState(service=service, repository=repository, settings=active_settings)

    @fastapi_app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @fastapi_app.post("/api/v1/urls", response_model=ShortUrlResponse, status_code=201)
    def create_short_url(payload: CreateShortUrlRequest, idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key")) -> ShortUrlResponse:
        app_state: AppState = fastapi_app.state.app_state
        try:
            record = app_state.service.create_short_url(
                original_url=str(payload.url),
                custom_alias=payload.custom_alias,
                expires_in_days=payload.expires_in_days,
                idempotency_key=idempotency_key,
            )
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except UrlCreationError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

        return ShortUrlResponse(
            short_code=record.short_code,
            short_url=f"{app_state.settings.base_url}/{record.short_code}",
            original_url=record.original_url,
            created_at=record.created_at,
            expires_at=record.expires_at,
        )

    @fastapi_app.get("/{short_code}")
    def redirect(short_code: str, request: Request) -> Response:
        app_state: AppState = fastapi_app.state.app_state
        record = app_state.service.resolve(short_code)
        if not record:
            raise HTTPException(status_code=404, detail="Short URL not found or expired")

        app_state.service.register_click(
            short_code=short_code,
            referrer=request.headers.get("referer"),
            user_agent=request.headers.get("user-agent"),
        )
        return RedirectResponse(url=record.original_url, status_code=307)

    @fastapi_app.get("/api/v1/urls/{short_code}", response_model=UrlDetailsResponse)
    def get_url_details(short_code: str) -> UrlDetailsResponse:
        app_state: AppState = fastapi_app.state.app_state
        record = app_state.service.resolve(short_code)
        if not record:
            raise HTTPException(status_code=404, detail="Short URL not found or expired")

        return UrlDetailsResponse(
            short_code=record.short_code,
            original_url=record.original_url,
            created_at=record.created_at,
            expires_at=record.expires_at,
            click_count=app_state.repository.click_count(short_code),
        )

    @fastapi_app.get("/api/v1/urls/{short_code}/analytics", response_model=AnalyticsResponse)
    def get_url_analytics(short_code: str) -> AnalyticsResponse:
        app_state: AppState = fastapi_app.state.app_state
        record = app_state.service.resolve(short_code)
        if not record:
            raise HTTPException(status_code=404, detail="Short URL not found or expired")

        total_clicks, unique_referrers, last_clicked_at = app_state.repository.analytics(short_code)
        return AnalyticsResponse(
            short_code=short_code,
            total_clicks=total_clicks,
            unique_referrers=unique_referrers,
            last_clicked_at=last_clicked_at,
        )

    return fastapi_app


app = create_app()


