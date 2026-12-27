"""Build the verified backend and current-user NSIS installer."""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]


def _run(command: list[str]) -> None:
    subprocess.run(command, cwd=REPOSITORY, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--source-commit", required=True)
    arguments = parser.parse_args()

    if sys.platform != "win32":
        raise RuntimeError("the maintained installer build is Windows-only")
    if re.fullmatch(r"[0-9a-f]{40}", arguments.source_commit) is None:
        raise ValueError("source commit must be a lowercase 40-character SHA")

    head = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=REPOSITORY,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    if head != arguments.source_commit:
        raise RuntimeError("source commit differs from checkout HEAD")
    status = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=REPOSITORY,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    if status.strip():
        raise RuntimeError("installer build requires a clean checkout")

    _run([sys.executable, "src/scripts/prepare_local_workstation.py"])
    _run(
        [
            sys.executable,
            "packaging/scripts/build_desktop_backend.py",
            "--source-commit",
            arguments.source_commit,
        ]
    )

    node = shutil.which("node.exe") or shutil.which("node")
    if not node:
        raise RuntimeError("Node 24+ is required for installer build tooling")
    cli = REPOSITORY / "frontend" / "node_modules" / "@tauri-apps" / "cli" / "tauri.js"
    if not cli.is_file():
        raise RuntimeError("locked @tauri-apps/cli is missing after frontend preparation")

    installer_config = REPOSITORY / "src-tauri" / "tauri.installer.conf.json"
    _run(
        [
            node,
            str(cli),
            "build",
            "--config",
            str(installer_config),
            "--bundles",
            "nsis",
        ]
    )

    target_root = Path(
        os.environ.get("CARGO_TARGET_DIR", REPOSITORY / "src-tauri" / "target")
    ).resolve()
    nsis_root = target_root / "release" / "bundle" / "nsis"
    installers = sorted(nsis_root.glob("*-setup.exe"))
    if len(installers) != 1:
        raise RuntimeError("expected exactly one NSIS installer artifact")

    runtime_root = REPOSITORY / "src-tauri" / "resources" / "backend"
    _run(
        [
            sys.executable,
            "packaging/scripts/verify_windows_installer.py",
            "--project-root",
            str(REPOSITORY),
            "--runtime-root",
            str(runtime_root),
            "--installer",
            str(installers[0]),
        ]
    )
    print(installers[0])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
