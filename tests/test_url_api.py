from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from url_shortener.app import create_app
from url_shortener.config import Settings


def build_client(tmp_path: Path) -> TestClient:
    app = create_app(
        app_settings=Settings(base_url="http://testserver", database_path=tmp_path / "test.db", code_length=7, max_create_retries=5),
        database_path=tmp_path / "test.db",
    )
    return TestClient(app)


def test_create_resolve_and_analytics_flow(tmp_path: Path) -> None:
    client = build_client(tmp_path)

    create_response = client.post("/api/v1/urls", json={"url": "https://example.com/products"})
    assert create_response.status_code == 201
    short_code = create_response.json()["short_code"]

    redirect_response = client.get(f"/{short_code}", follow_redirects=False)
    assert redirect_response.status_code == 307
    assert redirect_response.headers["location"] == "https://example.com/products"

    details_response = client.get(f"/api/v1/urls/{short_code}")
    assert details_response.status_code == 200
    assert details_response.json()["click_count"] == 1

    analytics_response = client.get(f"/api/v1/urls/{short_code}/analytics")
    assert analytics_response.status_code == 200
    assert analytics_response.json()["total_clicks"] == 1


def test_idempotency_key_reuses_result(tmp_path: Path) -> None:
    client = build_client(tmp_path)
    payload = {"url": "https://example.org/docs"}
    headers = {"Idempotency-Key": "same-request"}

    first = client.post("/api/v1/urls", json=payload, headers=headers)
    second = client.post("/api/v1/urls", json=payload, headers=headers)

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["short_code"] == second.json()["short_code"]


def test_idempotency_key_conflict_with_different_payload(tmp_path: Path) -> None:
    client = build_client(tmp_path)
    key_headers = {"Idempotency-Key": "conflict-key"}

    first = client.post("/api/v1/urls", json={"url": "https://example.org/a"}, headers=key_headers)
    second = client.post("/api/v1/urls", json={"url": "https://example.org/b"}, headers=key_headers)

    assert first.status_code == 201
    assert second.status_code == 409

