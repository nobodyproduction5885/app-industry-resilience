"""Launch the local Industry Resilience workstation."""

from __future__ import annotations

try:
    from src.scripts import _bootstrap  # noqa: F401
except (ModuleNotFoundError, ImportError):  # pragma: no cover - direct execution fallback
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from src.scripts import _bootstrap  # noqa: F401

import argparse
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from collections.abc import Sequence
from pathlib import Path
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIServer, make_server

from src.interfaces.workstation import DEFAULT_FRONTEND_DIST, WorkstationApp

REPO_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_ROOT = REPO_ROOT / "frontend"
FRONTEND_DIST = DEFAULT_FRONTEND_DIST


class _ThreadingWSGIServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True


def _wait_http(
    url: str,
    processes: Sequence[subprocess.Popen[bytes]] = (),
    timeout_seconds: float = 30.0,
) -> None:
    deadline = time.monotonic() + timeout_seconds
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        if any(process.poll() is not None for process in processes):
            raise RuntimeError("A workstation service exited before it was ready.")
        try:
            with urllib.request.urlopen(url, timeout=2) as response:  # noqa: S310
                if 200 <= response.status < 300:
                    return
        except (OSError, urllib.error.URLError) as exc:
            last_error = exc
        time.sleep(0.25)
    raise RuntimeError(f"Timed out waiting for {url}: {last_error}")


def _stop(process: subprocess.Popen[bytes] | None) -> None:
    if process is None or process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dev", action="store_true", help="Run the API plus Vite dev server.")
    parser.add_argument("--port", type=int, default=5173, help="Production workstation port.")
    parser.add_argument("--api-port", type=int, default=9000, help="Development API port.")
    parser.add_argument("--ui-port", type=int, default=5173, help="Development Vite port.")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args(argv)

    ports = [args.port]
    if args.dev:
        ports.extend([args.api_port, args.ui_port])
    if not all(1 <= port <= 65535 for port in ports):
        parser.error("ports must be between 1 and 65535")
    if args.dev and args.api_port == args.ui_port:
        parser.error("API and UI ports must be different in development mode")
    return args


def _check_ports(*ports: int) -> None:
    """Refuse occupied ports without adopting or stopping another service."""
    for port in ports:
        with socket.socket() as listener:
            try:
                listener.bind(("127.0.0.1", port))
            except OSError as exc:
                raise RuntimeError(f"Loopback port {port} is unavailable.") from exc


def _run_production(args: argparse.Namespace) -> int:
    index_path = FRONTEND_DIST / "index.html"
    if not index_path.is_file():
        print(
            "[industry-resilience] Frontend production build is missing. "
            "Run: npm ci --prefix frontend && npm --prefix frontend run build"
        )
        return 2

    _check_ports(args.port)
    workstation = WorkstationApp(static_root=FRONTEND_DIST)
    url = f"http://127.0.0.1:{args.port}"

    with make_server(
        "127.0.0.1",
        args.port,
        workstation,
        server_class=_ThreadingWSGIServer,
    ) as server:
        print(f"[industry-resilience] Workstation: {url}")
        print(f"[industry-resilience] API proxy: {url}/api")
        print("[industry-resilience] Press Ctrl+C to stop the local workstation.")
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\n[industry-resilience] Shutting down local workstation.")
    return 0


def _run_development(args: argparse.Namespace) -> int:
    node = shutil.which("node.exe") or shutil.which("node")
    if not node:
        print("[industry-resilience] Node 24+ is required for --dev mode.")
        return 2

    vite = FRONTEND_ROOT / "node_modules" / "vite" / "bin" / "vite.js"
    if not vite.is_file():
        print(
            "[industry-resilience] Frontend dependencies are missing. "
            "Run: npm ci --prefix frontend"
        )
        return 2

    api_url = f"http://127.0.0.1:{args.api_port}"
    ui_url = f"http://127.0.0.1:{args.ui_port}"
    ui_env = os.environ.copy()
    ui_env["INDUSTRY_API_PORT"] = str(args.api_port)

    api_process: subprocess.Popen[bytes] | None = None
    ui_process: subprocess.Popen[bytes] | None = None
    try:
        _check_ports(args.api_port, args.ui_port)
        api_process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "src.scripts.run_api",
                "--host",
                "127.0.0.1",
                "--port",
                str(args.api_port),
            ],
            cwd=REPO_ROOT,
        )
        ui_process = subprocess.Popen(
            [
                node,
                str(vite),
                "--host",
                "127.0.0.1",
                "--port",
                str(args.ui_port),
                "--strictPort",
            ],
            cwd=FRONTEND_ROOT,
            env=ui_env,
        )

        processes = (api_process, ui_process)
        _wait_http(f"{api_url}/health", processes)
        _wait_http(ui_url, processes)
        if any(process.poll() is not None for process in processes):
            raise RuntimeError("A workstation service exited before it was ready.")
        print(f"[industry-resilience] Development API: {api_url}")
        print(f"[industry-resilience] Development UI: {ui_url}")
        print("[industry-resilience] Press Ctrl+C to stop both development processes.")

        if not args.no_browser:
            webbrowser.open(ui_url)

        while True:
            api_code = api_process.poll()
            ui_code = ui_process.poll()
            if api_code is not None:
                print(f"[industry-resilience] API exited with code {api_code}.")
                return int(api_code)
            if ui_code is not None:
                print(f"[industry-resilience] UI exited with code {ui_code}.")
                return int(ui_code)
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n[industry-resilience] Shutting down development workstation.")
        return 0
    finally:
        try:
            _stop(ui_process)
        finally:
            _stop(api_process)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        return _run_development(args) if args.dev else _run_production(args)
    except (OSError, RuntimeError) as exc:
        print(f"[industry-resilience] Unable to start workstation: {exc}")
        return 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
