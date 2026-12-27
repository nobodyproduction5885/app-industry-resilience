"""Tests for the single-origin local workstation WSGI wrapper."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import pytest

from src.interfaces.workstation import WorkstationApp


def _request(
    app: WorkstationApp,
    path: str,
    *,
    method: str = "GET",
    query: str = "",
) -> tuple[str, dict[str, str], bytes]:
    captured: dict[str, Any] = {}

    def start_response(status: str, headers: list[tuple[str, str]]) -> None:
        captured["status"] = status
        captured["headers"] = dict(headers)

    body = b"".join(
        app(
            {
                "REQUEST_METHOD": method,
                "PATH_INFO": path,
                "QUERY_STRING": query,
                "CONTENT_LENGTH": "0",
                "wsgi.input": io.BytesIO(),
            },
            start_response,
        )
    )
    return str(captured["status"]), dict(captured["headers"]), body


def _static_root(tmp_path: Path) -> Path:
    root = tmp_path / "dist"
    (root / "assets").mkdir(parents=True)
    (root / "index.html").write_text("<html>workstation</html>", encoding="utf-8")
    (root / "assets" / "app-123.js").write_text("console.log('ok')", encoding="utf-8")
    return root


def test_workstation_serves_index_and_spa_fallback(tmp_path: Path) -> None:
    app = WorkstationApp(static_root=_static_root(tmp_path), api=lambda *_: [])

    root_status, root_headers, root_body = _request(app, "/")
    route_status, route_headers, route_body = _request(app, "/compare")

    assert root_status == "200 OK"
    assert route_status == "200 OK"
    assert root_body == route_body == b"<html>workstation</html>"
    assert root_headers["Cache-Control"] == "no-cache"
    assert root_headers["Content-Security-Policy"] == (
        "base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'"
    )
    assert root_headers["Referrer-Policy"] == "no-referrer"
    assert route_headers["X-Content-Type-Options"] == "nosniff"


def test_workstation_serves_built_assets_with_immutable_cache(tmp_path: Path) -> None:
    app = WorkstationApp(static_root=_static_root(tmp_path), api=lambda *_: [])

    status, headers, body = _request(app, "/assets/app-123.js")

    assert status == "200 OK"
    assert body == b"console.log('ok')"
    assert headers["Cache-Control"] == "public, max-age=31536000, immutable"
    assert headers["Content-Type"].startswith(("text/javascript", "application/javascript"))


def test_workstation_delegates_api_prefix_without_exposing_prefix(tmp_path: Path) -> None:
    seen: dict[str, str] = {}

    def api(environ: dict[str, Any], start_response):
        seen["path"] = environ["PATH_INFO"]
        seen["query"] = environ["QUERY_STRING"]
        start_response("200 OK", [("Content-Type", "application/json"), ("Content-Length", "2")])
        return [b"{}"]

    app = WorkstationApp(static_root=_static_root(tmp_path), api=api)

    status, _, body = _request(app, "/api/v1/meta/public-data", query="limit=1")

    assert status == "200 OK"
    assert body == b"{}"
    assert seen == {"path": "/v1/meta/public-data", "query": "limit=1"}


def test_workstation_rejects_traversal_and_missing_assets(tmp_path: Path) -> None:
    app = WorkstationApp(static_root=_static_root(tmp_path), api=lambda *_: [])

    traversal, _, _ = _request(app, "/../secret.txt")
    missing, _, _ = _request(app, "/assets/missing.js")

    assert traversal == "404 Not Found"
    assert missing == "404 Not Found"


def test_workstation_reports_missing_frontend_build(tmp_path: Path) -> None:
    app = WorkstationApp(static_root=tmp_path / "missing", api=lambda *_: [])

    status, headers, body = _request(app, "/")

    assert status == "503 Service Unavailable"
    assert headers["Cache-Control"] == "no-store"
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["Content-Security-Policy"].startswith("base-uri 'none'")
    assert headers["Referrer-Policy"] == "no-referrer"
    assert b"frontend build is unavailable" in body


@pytest.mark.parametrize(
    ("path", "method", "expected_status"),
    [
        ("/assets/missing.js", "GET", "404 Not Found"),
        ("/../secret.txt", "GET", "404 Not Found"),
        ("/", "POST", "405 Method Not Allowed"),
    ],
)
def test_workstation_error_responses_disable_content_sniffing(
    tmp_path: Path, path: str, method: str, expected_status: str
) -> None:
    app = WorkstationApp(static_root=_static_root(tmp_path), api=lambda *_: [])

    status, headers, _ = _request(app, path, method=method)

    assert status == expected_status
    assert headers["X-Content-Type-Options"] == "nosniff"


def test_workstation_head_returns_headers_without_body(tmp_path: Path) -> None:
    app = WorkstationApp(static_root=_static_root(tmp_path), api=lambda *_: [])

    status, headers, body = _request(app, "/", method="HEAD")

    assert status == "200 OK"
    assert int(headers["Content-Length"]) > 0
    assert body == b""
