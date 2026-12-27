"""Single-origin WSGI wrapper for the built local React workstation."""

from __future__ import annotations

import mimetypes
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from src.interfaces.api.app import app as api_app

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FRONTEND_DIST = REPO_ROOT / "frontend" / "dist"
_API_PREFIX = "/api"


class WorkstationApp:
    """Serve the built React SPA and proxy /api/* to the canonical Python API."""

    def __init__(
        self,
        *,
        static_root: Path = DEFAULT_FRONTEND_DIST,
        api: Callable[..., Any] = api_app,
    ) -> None:
        self.static_root = static_root.resolve()
        self.api = api

    def __call__(
        self,
        environ: dict[str, Any],
        start_response: Callable[..., Any],
    ) -> list[bytes]:
        path = str(environ.get("PATH_INFO", "/") or "/")
        if path == _API_PREFIX or path.startswith(f"{_API_PREFIX}/"):
            forwarded = dict(environ)
            forwarded["PATH_INFO"] = path[len(_API_PREFIX) :] or "/"
            return list(self.api(forwarded, start_response))

        method = str(environ.get("REQUEST_METHOD", "GET")).upper()
        if method not in {"GET", "HEAD"}:
            return self._response(
                start_response,
                "405 Method Not Allowed",
                b"",
                "text/plain; charset=utf-8",
                [("Allow", "GET, HEAD")],
                head=method == "HEAD",
            )
        return self._serve_static(path, start_response, head=method == "HEAD")

    def _serve_static(
        self,
        request_path: str,
        start_response: Callable[..., Any],
        *,
        head: bool,
    ) -> list[bytes]:
        index_path = self.static_root / "index.html"
        if not index_path.is_file():
            return self._response(
                start_response,
                "503 Service Unavailable",
                b"Workstation frontend build is unavailable.",
                "text/plain; charset=utf-8",
                [("Cache-Control", "no-store")],
                head=head,
            )

        decoded = unquote(request_path)
        relative = decoded.lstrip("/")
        target = index_path if not relative else (self.static_root / relative).resolve()

        if relative:
            try:
                target.relative_to(self.static_root)
            except ValueError:
                return self._not_found(start_response, head=head)

        if not target.is_file():
            if Path(relative).suffix:
                return self._not_found(start_response, head=head)
            target = index_path

        data = target.read_bytes()
        media_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if media_type.startswith("text/") or media_type in {
            "application/javascript",
            "application/json",
            "image/svg+xml",
        }:
            media_type = f"{media_type}; charset=utf-8"

        headers: list[tuple[str, str]] = []
        if target == index_path:
            headers.append(("Cache-Control", "no-cache"))
        elif _is_built_asset(target, self.static_root):
            headers.append(("Cache-Control", "public, max-age=31536000, immutable"))
        else:
            headers.append(("Cache-Control", "no-cache"))

        return self._response(
            start_response,
            "200 OK",
            data,
            media_type,
            headers,
            head=head,
        )

    def _not_found(self, start_response: Callable[..., Any], *, head: bool) -> list[bytes]:
        return self._response(
            start_response,
            "404 Not Found",
            b"Not Found",
            "text/plain; charset=utf-8",
            [("Cache-Control", "no-store")],
            head=head,
        )

    @staticmethod
    def _response(
        start_response: Callable[..., Any],
        status: str,
        data: bytes,
        media_type: str,
        extra_headers: list[tuple[str, str]],
        *,
        head: bool,
    ) -> list[bytes]:
        headers = [
            ("Content-Type", media_type),
            ("Content-Length", str(len(data))),
            ("X-Content-Type-Options", "nosniff"),
            (
                "Content-Security-Policy",
                "base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'",
            ),
            ("Referrer-Policy", "no-referrer"),
            *extra_headers,
        ]
        start_response(status, headers)
        return [b"" if head else data]


def _is_built_asset(path: Path, root: Path) -> bool:
    try:
        relative = path.relative_to(root)
    except ValueError:
        return False
    return bool(relative.parts) and relative.parts[0] == "assets"


__all__ = ["DEFAULT_FRONTEND_DIST", "WorkstationApp"]
