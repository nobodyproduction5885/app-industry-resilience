"""Build, manifest, and stage the pinned desktop backend runtime."""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
if str(REPOSITORY) not in sys.path:
    sys.path.insert(0, str(REPOSITORY))

from src.desktop.runtime_manifest import generate_runtime_manifest  # noqa: E402

PRODUCT_VERSION = "0.4.0"
PYINSTALLER_VERSION = "6.22.3"
RUNTIME_DIRECTORY_NAME = "industry-resilience-backend"


def main() -> int:
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path(".validation") / "desktop-backend",
    )
    parser.add_argument(
        "--stage-root",
        type=Path,
        default=Path("src-tauri") / "resources" / "backend",
    )
    arguments = parser.parse_args()

    if re.fullmatch(r"[0-9a-f]{40}", arguments.source_commit) is None:
        raise ValueError("source commit must be a lowercase 40-character SHA")

    installed = version("pyinstaller")
    if installed != PYINSTALLER_VERSION:
        raise RuntimeError(f"PyInstaller {PYINSTALLER_VERSION} is required; found {installed}.")

    output_root = _safe_validation_output(arguments.output_root)
    stage_root = _safe_stage_root(arguments.stage_root)
    dist = output_root / "dist"
    work = output_root / "work"

    frontend = REPOSITORY / "frontend" / "dist" / "index.html"
    if not frontend.is_file():
        raise RuntimeError(
            "frontend/dist is missing; run python src/scripts/prepare_local_workstation.py first"
        )

    environment = dict(os.environ)
    environment["PYTHONPATH"] = str(REPOSITORY)

    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--distpath",
            str(dist),
            "--workpath",
            str(work),
            str(REPOSITORY / "packaging" / "pyinstaller" / "industry-resilience-backend.spec"),
        ],
        cwd=REPOSITORY,
        env=environment,
        check=True,
    )

    runtime_root = dist / RUNTIME_DIRECTORY_NAME
    generate_runtime_manifest(
        runtime_root,
        product_version=PRODUCT_VERSION,
        source_commit=arguments.source_commit,
        requirements_file=REPOSITORY / "requirements.txt",
        desktop_build_requirements=REPOSITORY / "packaging" / "requirements-desktop-build.txt",
        frontend_lock=REPOSITORY / "frontend" / "package-lock.json",
        pyinstaller_version=installed,
    )

    if stage_root.exists():
        shutil.rmtree(stage_root)
    stage_root.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(runtime_root, stage_root)
    print(stage_root)
    return 0


def _safe_validation_output(requested: Path) -> Path:
    candidate = (
        (REPOSITORY / requested).resolve() if not requested.is_absolute() else requested.resolve()
    )
    allowed = (REPOSITORY / ".validation").resolve()
    if candidate == allowed or allowed not in candidate.parents:
        raise ValueError("build output must be below repository .validation")
    candidate.mkdir(parents=True, exist_ok=True)
    return candidate


def _safe_stage_root(requested: Path) -> Path:
    candidate = (
        (REPOSITORY / requested).resolve() if not requested.is_absolute() else requested.resolve()
    )
    allowed = (REPOSITORY / "src-tauri" / "resources").resolve()
    if candidate == allowed or allowed not in candidate.parents:
        raise ValueError("stage root must be below src-tauri/resources")
    return candidate


if __name__ == "__main__":
    raise SystemExit(main())
