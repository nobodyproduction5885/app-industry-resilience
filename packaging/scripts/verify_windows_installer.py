"""CLI wrapper for Windows desktop installer verification."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
if str(REPOSITORY) not in sys.path:
    sys.path.insert(0, str(REPOSITORY))

from src.desktop.installer_policy import verify_artifacts, verify_source_policy  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--project-root", type=Path, required=True)
    parser.add_argument("--runtime-root", type=Path)
    parser.add_argument("--installer", type=Path)
    arguments = parser.parse_args()
    result = verify_artifacts(
        verify_source_policy(arguments.project_root),
        runtime_root=arguments.runtime_root,
        installer=arguments.installer,
    )
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
