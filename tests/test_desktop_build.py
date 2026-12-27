"""Guard rails for desktop build inputs, before PyInstaller can run."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "packaging/scripts/build_desktop_backend.py"


@pytest.fixture
def builder():
    spec = importlib.util.spec_from_file_location("desktop_build_under_test", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("commit", ["short", "A" * 40, "../" + "a" * 37, "g" * 40])
def test_builder_rejects_invalid_source_identity(builder, monkeypatch, commit: str) -> None:
    monkeypatch.setattr(builder.sys, "argv", [str(SCRIPT), "--source-commit", commit])
    with pytest.raises(ValueError, match="40-character SHA"):
        builder.main()


def test_builder_rejects_unpinned_pyinstaller(builder, monkeypatch) -> None:
    monkeypatch.setattr(builder.sys, "argv", [str(SCRIPT), "--source-commit", "a" * 40])
    monkeypatch.setattr(builder, "version", lambda _name: "6.22.2")
    with pytest.raises(RuntimeError, match="6.22.3 is required"):
        builder.main()


def test_builder_refuses_output_outside_validation(builder, tmp_path: Path, monkeypatch) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setattr(builder, "REPOSITORY", repo)
    for requested in [tmp_path / "outside", Path("../outside"), Path(".validation")]:
        with pytest.raises(ValueError, match="below repository .validation"):
            builder._safe_validation_output(requested)
    assert not (tmp_path / "outside").exists()
    assert builder._safe_validation_output(Path(".validation/owned")) == repo / ".validation/owned"


def test_frozen_entrypoint_uses_bundle_data_and_preserves_readiness(tmp_path: Path) -> None:
    import json
    import os
    import shutil
    import subprocess
    import sys
    import urllib.request

    repo = SCRIPT.parents[2]
    bundle = tmp_path / "bundle"
    (bundle / "frontend/dist").mkdir(parents=True)
    (bundle / "frontend/dist/index.html").write_text("<html>workstation</html>", encoding="utf-8")
    (bundle / "data").mkdir()
    shutil.copy2(repo / "data/sample_industries.csv", bundle / "data/sample_industries.csv")
    (bundle / "extensions").mkdir()
    shutil.copy2(repo / "extensions/manifest.json", bundle / "extensions/manifest.json")
    original_bundle = {
        path.relative_to(bundle): path.read_bytes() for path in bundle.rglob("*") if path.is_file()
    }
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    entry = repo / "packaging/pyinstaller/industry_resilience_backend.py"
    program = (
        "import logging,runpy,sys;"
        f"sys.path.insert(0,{str(repo)!r});"
        f"sys._MEIPASS={str(bundle)!r};"
        f"runpy.run_path({str(entry)!r},run_name='__main__')"
    )
    environment = dict(os.environ, PYTHON_DOTENV_DISABLED="1", PYTHONDONTWRITEBYTECODE="1")
    environment.update(TEMP=str(scratch), TMP=str(scratch), TMPDIR=str(scratch))
    for key in ("BEA_API_KEY", "CENSUS_API_KEY"):
        environment.pop(key, None)
    with subprocess.Popen(
        [sys.executable, "-c", program],
        cwd=tmp_path,
        env=environment,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ) as process:
        assert process.stdout is not None and process.stdin is not None
        try:
            ready = json.loads(process.stdout.readline())
            assert ready["ready"] is True
            request = urllib.request.Request(
                ready["endpoint"] + "/api/v1/evaluate",
                data=json.dumps({"source": "sample", "year": 2021}).encode(),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(request, timeout=5) as response:
                result = json.load(response)
                assert response.status == 200
                assert len(result["dataset"]["full"]) > 0
            with urllib.request.urlopen(ready["endpoint"] + "/api/health", timeout=5) as response:
                health = json.load(response)
                extensions = next(
                    item for item in health["components"] if item["name"] == "extensions"
                )
                assert extensions["status"] == "pass"
        finally:
            process.stdin.close()
            process.wait(timeout=5)
        assert process.returncode == 0
        assert process.stdout.read() == ""
        assert process.stderr is not None
        assert "Traceback" not in process.stderr.read()
    assert original_bundle == {
        path.relative_to(bundle): path.read_bytes() for path in bundle.rglob("*") if path.is_file()
    }
    assert not list(scratch.glob("industry-resilience-session-*"))
