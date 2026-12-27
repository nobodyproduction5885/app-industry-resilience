"""Windows desktop installer source policy and artifact verification."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, cast

from src.desktop.runtime_manifest import verify_runtime_manifest

EXPECTED_PRODUCT = "Industry Resilience"
EXPECTED_VERSION = "0.4.0"
EXPECTED_IDENTIFIER = "com.nobodyworld.industryresilience"
MIN_INSTALLER_BYTES = 1_000_000


class InstallerVerificationError(RuntimeError):
    """Committed installer policy or a candidate artifact is inconsistent."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise InstallerVerificationError(message)


def _load_json(path: Path) -> dict[str, Any]:
    def reject_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise InstallerVerificationError(f"duplicate JSON field in {path.name}")
            result[key] = value
        return result

    value = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=reject_duplicates)
    _require(isinstance(value, dict), f"{path.name} must contain an object")
    return cast(dict[str, Any], value)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def verify_source_policy(project_root: Path) -> dict[str, Any]:
    root = project_root.resolve(strict=True)
    tauri_root = root / "src-tauri"
    base = _load_json(tauri_root / "tauri.conf.json")
    installer = _load_json(tauri_root / "tauri.installer.conf.json")
    capability = _load_json(tauri_root / "capabilities" / "main.json")
    package = _load_json(root / "frontend" / "package.json")

    _require(base.get("productName") == EXPECTED_PRODUCT, "product identity differs")
    _require(base.get("version") == EXPECTED_VERSION, "product version differs")
    _require(base.get("identifier") == EXPECTED_IDENTIFIER, "bundle identifier differs")

    app = base.get("app")
    _require(isinstance(app, dict), "Tauri app configuration is missing")
    app = cast(dict[str, Any], app)
    _require(app.get("withGlobalTauri") is True, "native bridge injection is disabled")
    security = app.get("security")
    _require(isinstance(security, dict), "Tauri security configuration is missing")
    security = cast(dict[str, Any], security)
    _require(
        security.get("capabilities") == ["main-capability"],
        "Tauri capability allowlist differs",
    )

    _require(capability.get("windows") == ["main"], "native capability is not main-window only")
    _require(
        capability.get("local") is False, "native capability unexpectedly covers local app URLs"
    )
    _require(
        capability.get("remote") == {"urls": ["http://127.0.0.1:*/*"]},
        "native capability remote origin differs",
    )
    _require(
        capability.get("permissions") == ["allow-native-open-csv", "allow-native-save-artifact"],
        "native capability permissions differ",
    )

    bundle = installer.get("bundle")
    _require(isinstance(bundle, dict), "installer bundle configuration is missing")
    bundle = cast(dict[str, Any], bundle)
    _require(bundle.get("active") is True, "installer bundle is not active")
    _require(bundle.get("targets") == ["nsis"], "NSIS must be the only bundle target")
    _require(bundle.get("licenseFile") == "../LICENSE", "product license is not bundled")
    _require(
        bundle.get("resources") == {"resources/backend/": "backend/"},
        "installer resources differ from verified-backend allowlist",
    )
    _require(bundle.get("icon") == ["icons/icon.ico"], "installer icon allowlist differs")

    windows = bundle.get("windows")
    _require(isinstance(windows, dict), "Windows bundle configuration is missing")
    windows = cast(dict[str, Any], windows)
    _require(
        windows.get("webviewInstallMode") == {"type": "downloadBootstrapper"},
        "WebView2 must use the lightweight bootstrapper when missing",
    )
    _require(windows.get("bundleVCRuntime") is True, "Visual C++ runtime is not bundled")

    nsis = windows.get("nsis")
    _require(isinstance(nsis, dict), "NSIS configuration is missing")
    nsis = cast(dict[str, Any], nsis)
    _require(nsis.get("installMode") == "currentUser", "installer is not current-user")
    _require(nsis.get("installerIcon") == "icons/icon.ico", "NSIS icon differs")
    _require(nsis.get("startMenuFolder") == EXPECTED_PRODUCT, "Start Menu identity differs")
    _require(nsis.get("displayLanguageSelector") is False, "language selector must stay disabled")
    _require(
        "template" not in nsis and "installerHooks" not in nsis,
        "custom NSIS deletion hooks are not allowed",
    )

    dev_dependencies = package.get("devDependencies")
    _require(isinstance(dev_dependencies, dict), "frontend devDependencies are missing")
    _require(
        cast(dict[str, Any], dev_dependencies).get("@tauri-apps/cli") == "2.12.0",
        "Tauri npm CLI pin differs",
    )

    lib_text = (tauri_root / "src" / "lib.rs").read_text(encoding="utf-8")
    for required in (
        'join("Nobodyworld").join("IndustryResilience")',
        'data_directory(app_data.join("webview"))',
        'env("CACHE_DIR", app_data.join("cache"))',
        'env("OBSERVABILITY_SNAPSHOT_DIR", app_data.join("observability"))',
        'env("INDUSTRY_RESILIENCE_LOG_DIR", app_data.join("logs"))',
        "authorize_native_caller",
        ".on_navigation(",
        'authorize_caller("main", target.as_str(), expected_port, true)',
        ".on_new_window(|_, _| tauri::webview::NewWindowResponse::Deny)",
    ):
        _require(required in lib_text, f"native lifecycle/security contract is missing {required}")

    native_text = (tauri_root / "src" / "native_files.rs").read_text(encoding="utf-8")
    for required in (
        "window: WebviewWindow",
        "authority: State<'_, NativeAuthority>",
        "runtime: State<'_, Runtime>",
        "authorize_native_caller(&window, &authority, &runtime)?",
        "spawn_blocking",
        "read_bounded(file, MAX_IMPORT_BYTES)",
        "value.len() > encoded_limit",
    ):
        _require(
            required in native_text, f"native file authority/bounds contract is missing {required}"
        )

    build_text = (tauri_root / "build.rs").read_text(encoding="utf-8")
    _require(
        '.commands(&["native_open_csv", "native_save_artifact"])' in build_text,
        "registered native command allowlist differs",
    )

    workstation_text = (root / "src" / "interfaces" / "workstation.py").read_text(encoding="utf-8")
    for required in (
        '"Content-Security-Policy"',
        "\"base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'\"",
        '("Referrer-Policy", "no-referrer")',
    ):
        _require(
            required in workstation_text, f"workstation response hardening is missing {required}"
        )

    return {
        "product": EXPECTED_PRODUCT,
        "version": EXPECTED_VERSION,
        "identifier": EXPECTED_IDENTIFIER,
        "installMode": "currentUser",
        "webviewMode": "downloadBootstrapper",
        "bundleVCRuntime": True,
        "runtimeManifestVerification": True,
        "nativePermissions": capability["permissions"],
        "appDataNamespace": r"%LOCALAPPDATA%\Nobodyworld\IndustryResilience",
        "normalUninstallPreservesAppDataByPolicy": True,
    }


def verify_artifacts(
    summary: dict[str, Any],
    *,
    runtime_root: Path | None,
    installer: Path | None,
) -> dict[str, Any]:
    result = dict(summary)
    if runtime_root is not None:
        runtime = runtime_root.resolve(strict=True)
        manifest = verify_runtime_manifest(runtime)
        result["runtimeFileCount"] = len(manifest["files"]) + 1
        result["runtimeManifestSha256"] = _sha256(runtime / "runtime-manifest.json")
    if installer is not None:
        setup = installer.resolve(strict=True)
        name = setup.name
        _require(name.lower().endswith("-setup.exe"), "installer filename is not an NSIS setup")
        _require(EXPECTED_VERSION in name, "installer filename does not include product version")
        _require(setup.stat().st_size > MIN_INSTALLER_BYTES, "installer is unexpectedly small")
        result["installerName"] = name
        result["installerSize"] = setup.stat().st_size
        result["installerSha256"] = _sha256(setup)
    return result


__all__ = [
    "InstallerVerificationError",
    "verify_artifacts",
    "verify_source_policy",
]
