"""PyInstaller entry point for the Industry Resilience desktop backend."""

from __future__ import annotations

import atexit
import logging
import os
import shutil
import sys
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import mkdtemp


def _remove_session(session_root: Path, original_directory: Path) -> None:
    # Frozen hooks may import logging before this bootstrap registers cleanup.
    logging.shutdown()
    os.chdir(original_directory)
    shutil.rmtree(session_root)


def main() -> int:
    bundle_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    # Canonical loaders use relative paths, while caches/logs must never alter
    # the verified payload. This disposable session is not persistent app data.
    session_root = Path(mkdtemp(prefix="industry-resilience-session-"))
    atexit.register(_remove_session, session_root, Path.cwd())
    shutil.copytree(bundle_root / "data", session_root / "data")
    (session_root / "extensions").mkdir()
    shutil.copy2(bundle_root / "extensions" / "manifest.json", session_root / "extensions")
    os.chdir(session_root)
    # Register cleanup before imports so extension/logging exit hooks run first.
    # Logging config captures stdout during import; reserve stdout for readiness.
    with redirect_stdout(sys.stderr):
        from src.scripts.run_desktop_backend import main as backend_main

    static_root = bundle_root / "frontend" / "dist"
    return backend_main(["--static-root", str(static_root)])


if __name__ == "__main__":
    raise SystemExit(main())
