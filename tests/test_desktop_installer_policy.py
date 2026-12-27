"""Desktop installer source-policy tests."""

from __future__ import annotations

from pathlib import Path

from src.desktop.installer_policy import verify_source_policy

ROOT = Path(__file__).resolve().parents[1]


def test_windows_installer_source_policy_is_bounded() -> None:
    result = verify_source_policy(ROOT)

    assert result["product"] == "Industry Resilience"
    assert result["version"] == "0.4.0"
    assert result["installMode"] == "currentUser"
    assert result["webviewMode"] == "downloadBootstrapper"
    assert result["bundleVCRuntime"] is True
    assert result["runtimeManifestVerification"] is True
    assert result["nativePermissions"] == [
        "allow-native-open-csv",
        "allow-native-save-artifact",
    ]
    assert result["appDataNamespace"].endswith(r"Nobodyworld\IndustryResilience")
    assert result["normalUninstallPreservesAppDataByPolicy"] is True
