"""Prepare the built React bundle used by production local workstation mode."""

from __future__ import annotations

try:
    from src.scripts import _bootstrap  # noqa: F401
except (ModuleNotFoundError, ImportError):  # pragma: no cover - direct execution fallback
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from src.scripts import _bootstrap  # noqa: F401

import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_ROOT = REPO_ROOT / "frontend"
FRONTEND_DIST = FRONTEND_ROOT / "dist"


def main() -> int:
    npm = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm:
        print("[industry-resilience] npm is required to prepare the workstation frontend.")
        return 2

    commands = [
        [npm, "ci", "--prefix", str(FRONTEND_ROOT)],
        [npm, "--prefix", str(FRONTEND_ROOT), "run", "build"],
    ]
    for command in commands:
        result = subprocess.run(command, cwd=REPO_ROOT, check=False)
        if result.returncode != 0:
            print(
                "[industry-resilience] Frontend preparation failed "
                f"with exit code {result.returncode}."
            )
            return int(result.returncode)

    index_path = FRONTEND_DIST / "index.html"
    if not index_path.is_file():
        print("[industry-resilience] Frontend build completed without frontend/dist/index.html.")
        return 1

    print(f"[industry-resilience] Production workstation bundle ready: {FRONTEND_DIST}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
