"""Deterministic exact-file manifest for the frozen desktop backend."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import sys
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

RUNTIME_MANIFEST_NAME = "runtime-manifest.json"
RUNTIME_MANIFEST_SCHEMA = 1
MAX_MANIFEST_BYTES = 2 * 1024 * 1024
MAX_MANIFEST_FILES = 20_000
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_IDENTITY_RE = re.compile(r"^[ -~]{1,128}$")
_FIELDS = frozenset(
    {
        "schema",
        "product_version",
        "python_version",
        "source_commit",
        "requirements_sha256",
        "desktop_build_requirements_sha256",
        "frontend_lock_sha256",
        "pyinstaller_version",
        "files",
    }
)
_FILE_FIELDS = frozenset({"path", "sha256", "size"})


class RuntimeManifestError(RuntimeError):
    """Frozen runtime manifest or payload validation failed."""


@dataclass(frozen=True, slots=True)
class RuntimeFile:
    path: str
    sha256: str
    size: int

    def as_json(self) -> dict[str, str | int]:
        return {"path": self.path, "sha256": self.sha256, "size": self.size}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def generate_runtime_manifest(
    runtime_root: Path,
    *,
    product_version: str,
    source_commit: str,
    requirements_file: Path,
    desktop_build_requirements: Path,
    frontend_lock: Path,
    pyinstaller_version: str,
) -> Path:
    root = _resolved_root(runtime_root)
    files = tuple(_walk_payload(root))
    if not files:
        raise RuntimeManifestError("runtime payload is empty")
    payload: dict[str, Any] = {
        "schema": RUNTIME_MANIFEST_SCHEMA,
        "product_version": _safe_identity(product_version, "product version"),
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "source_commit": _source_commit(source_commit),
        "requirements_sha256": sha256_file(requirements_file.resolve()),
        "desktop_build_requirements_sha256": sha256_file(desktop_build_requirements.resolve()),
        "frontend_lock_sha256": sha256_file(frontend_lock.resolve()),
        "pyinstaller_version": _safe_identity(pyinstaller_version, "PyInstaller version"),
        "files": [entry.as_json() for entry in files],
    }
    encoded = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8")
    if len(encoded) > MAX_MANIFEST_BYTES:
        raise RuntimeManifestError("runtime manifest exceeds the size limit")
    path = root / RUNTIME_MANIFEST_NAME
    temporary = path.with_name(f".{path.name}.tmp")
    try:
        temporary.write_bytes(encoded)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    verify_runtime_manifest(root)
    return path


def verify_runtime_manifest(runtime_root: Path) -> Mapping[str, Any]:
    root = _resolved_root(runtime_root)
    path = root / RUNTIME_MANIFEST_NAME
    try:
        if _is_link_like(path):
            raise RuntimeManifestError("runtime manifest must not be a link")
        if path.stat().st_size > MAX_MANIFEST_BYTES:
            raise RuntimeManifestError("runtime manifest exceeds the size limit")
        value = json.loads(path.read_text(encoding="utf-8"))
    except RuntimeManifestError:
        raise
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeManifestError("runtime manifest is unreadable") from exc

    if not isinstance(value, dict) or frozenset(value) != _FIELDS:
        raise RuntimeManifestError("runtime manifest fields are invalid")
    if value["schema"] != RUNTIME_MANIFEST_SCHEMA:
        raise RuntimeManifestError("runtime manifest schema is unsupported")
    for field in {"product_version", "python_version", "pyinstaller_version"}:
        _safe_identity(value[field], field.replace("_", " "))
    _source_commit(value["source_commit"])
    for field in {
        "requirements_sha256",
        "desktop_build_requirements_sha256",
        "frontend_lock_sha256",
    }:
        digest = value[field]
        if not isinstance(digest, str) or _SHA256_RE.fullmatch(digest) is None:
            raise RuntimeManifestError(f"{field.replace('_', ' ')} is invalid")

    entries = value["files"]
    if not isinstance(entries, list) or not 1 <= len(entries) <= MAX_MANIFEST_FILES:
        raise RuntimeManifestError("runtime manifest file count is invalid")

    expected: dict[str, RuntimeFile] = {}
    prior = ""
    for raw in entries:
        entry = _parse_file(raw)
        if entry.path <= prior or entry.path in expected:
            raise RuntimeManifestError("runtime manifest paths must be unique and sorted")
        prior = entry.path
        expected[entry.path] = entry

    actual = {item.path: item for item in _walk_payload(root)}
    if set(actual) != set(expected):
        raise RuntimeManifestError("runtime payload file set differs from manifest")
    for relative, expected_entry in expected.items():
        actual_entry = actual[relative]
        if actual_entry.size != expected_entry.size or actual_entry.sha256 != expected_entry.sha256:
            raise RuntimeManifestError(f"runtime payload integrity failed for {relative}")
    return value


def _walk_payload(root: Path) -> Iterator[RuntimeFile]:
    found: list[RuntimeFile] = []
    pending = [root]
    while pending:
        for path in pending.pop().iterdir():
            if _is_link_like(path):
                raise RuntimeManifestError("runtime payload must not contain links")
            if path.is_dir():
                pending.append(path)
                continue
            if path == root / RUNTIME_MANIFEST_NAME:
                continue
            if not path.is_file():
                raise RuntimeManifestError("runtime payload contains a non-file entry")
            relative = path.relative_to(root).as_posix()
            _safe_relative_path(relative)
            found.append(RuntimeFile(relative, sha256_file(path), path.stat().st_size))
            if len(found) > MAX_MANIFEST_FILES:
                raise RuntimeManifestError("runtime payload exceeds the file-count limit")
    yield from sorted(found, key=lambda item: item.path)


def _parse_file(value: object) -> RuntimeFile:
    if not isinstance(value, dict) or frozenset(value) != _FILE_FIELDS:
        raise RuntimeManifestError("runtime manifest file entry is invalid")
    path = value.get("path")
    digest = value.get("sha256")
    size = value.get("size")
    if not isinstance(path, str):
        raise RuntimeManifestError("runtime manifest path is invalid")
    _safe_relative_path(path)
    if not isinstance(digest, str) or _SHA256_RE.fullmatch(digest) is None:
        raise RuntimeManifestError("runtime manifest hash is invalid")
    if isinstance(size, bool) or not isinstance(size, int) or size < 0:
        raise RuntimeManifestError("runtime manifest size is invalid")
    return RuntimeFile(path, digest, size)


def _safe_relative_path(value: str) -> None:
    path = PurePosixPath(value)
    if (
        not value
        or "\\" in value
        or path.is_absolute()
        or str(path) != value
        or any(part in {"", ".", ".."} for part in path.parts)
        or ":" in path.parts[0]
    ):
        raise RuntimeManifestError("runtime manifest path is unsafe")


def _safe_identity(value: object, label: str) -> str:
    if not isinstance(value, str) or _IDENTITY_RE.fullmatch(value) is None:
        raise RuntimeManifestError(f"{label} is invalid")
    return value


def _source_commit(value: object) -> str:
    text = _safe_identity(value, "source commit")
    if re.fullmatch(r"[0-9a-f]{40}", text) is None:
        raise RuntimeManifestError("source commit is invalid")
    return text


def _resolved_root(path: Path) -> Path:
    if any(_is_link_like(part) for part in (path, *path.parents)):
        raise RuntimeManifestError("runtime root must not contain links")
    try:
        root = path.resolve(strict=True)
    except OSError as exc:
        raise RuntimeManifestError("runtime root is unavailable") from exc
    if not root.is_dir() or _is_link_like(root):
        raise RuntimeManifestError("runtime root is invalid")
    return root


def _is_link_like(path: Path) -> bool:
    try:
        metadata = path.lstat()
    except OSError:
        return False
    return stat.S_ISLNK(metadata.st_mode) or bool(
        getattr(metadata, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


__all__ = [
    "RUNTIME_MANIFEST_NAME",
    "RuntimeManifestError",
    "generate_runtime_manifest",
    "sha256_file",
    "verify_runtime_manifest",
]
