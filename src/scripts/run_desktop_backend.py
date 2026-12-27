"""Owned desktop backend protocol for the Tauri shell."""

from __future__ import annotations

try:
    from src.scripts import _bootstrap  # noqa: F401
except (ModuleNotFoundError, ImportError):  # pragma: no cover - direct execution fallback
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from src.scripts import _bootstrap  # noqa: F401

import argparse
import json
import sys
import threading
from collections.abc import Sequence
from pathlib import Path
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIServer, make_server

from src.interfaces.workstation import DEFAULT_FRONTEND_DIST, WorkstationApp


class _ThreadingWSGIServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--static-root", type=Path, default=DEFAULT_FRONTEND_DIST)
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error("port must be between 0 and 65535")
    return args


def _emit(payload: dict[str, object]) -> None:
    print(json.dumps(payload, sort_keys=True, separators=(",", ":")), flush=True)


def _serve_until_stdin_closes(
    server: WSGIServer,
    *,
    stdin=None,
) -> None:
    source = stdin if stdin is not None else sys.stdin.buffer
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        source.read()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    static_root = args.static_root.resolve()
    if not (static_root / "index.html").is_file():
        _emit({"ready": False, "error": "frontend-build-missing"})
        return 2

    try:
        server = make_server(
            "127.0.0.1",
            args.port,
            WorkstationApp(static_root=static_root),
            server_class=_ThreadingWSGIServer,
        )
    except OSError:
        _emit({"ready": False, "error": "loopback-bind-failed"})
        return 1

    endpoint = f"http://127.0.0.1:{server.server_port}"
    _emit({"ready": True, "endpoint": endpoint})
    _serve_until_stdin_closes(server)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
