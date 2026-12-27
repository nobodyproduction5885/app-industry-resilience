"""Keep the illustrative two-case commercial brief aligned with the scenario engine."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.application.scenario_planner import ScenarioAdjustment, plan_scenario

ROOT = Path(__file__).resolve().parents[1]
BRIEF = ROOT / "docs/pilots/SAMPLE_COST_EXPOSURE_BRIEF_NAICS_311.md"


@pytest.mark.parametrize(
    (
        "gross_delta",
        "materials_delta",
        "expected_output",
        "expected_materials",
        "ratio",
        "share",
    ),
    [
        (-10, 8, 813690.0, 596916.0, 1.3631566251, 73.3591416879),
        (-5, 15, 858895.0, 635605.0, 1.3513030892, 74.0026429307),
    ],
)
def test_pilot_brief_cases_match_sample_scenario_planner(
    gross_delta: int,
    materials_delta: int,
    expected_output: float,
    expected_materials: float,
    ratio: float,
    share: float,
) -> None:
    sample = pd.read_csv(ROOT / "data/sample_industries.csv", dtype={"industry_code": str})
    result = plan_scenario(
        sample,
        [
            ScenarioAdjustment(
                industry_codes=["311"],
                gross_output_delta_pct=gross_delta,
                materials_cost_delta_pct=materials_delta,
            )
        ],
    )
    target = result.scenario.set_index("industry_code").loc["311"]
    baseline = result.baseline.set_index("industry_code").loc["311"]

    assert baseline["gross_output"] == 904100.0
    assert baseline["materials_cost"] == 552700.0
    assert target["gross_output"] == pytest.approx(expected_output)
    assert target["materials_cost"] == pytest.approx(expected_materials)
    assert target["idiot_index"] == pytest.approx(ratio)
    assert target["materials_share_pct"] == pytest.approx(share)

    brief = BRIEF.read_text(encoding="utf-8")
    assert "2021 illustrative eight-industry dataset" in brief
    assert "not accounting-balanced or causal forecasts" in brief
    assert f"{expected_output:,.4f}" in brief
    assert f"{expected_materials:,.4f}" in brief
    assert f"{ratio:,.4f}" in brief
    assert f"{share:,.4f}%" in brief
