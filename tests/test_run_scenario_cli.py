"""Regression checks for truthful scenario CLI impact summaries."""

from __future__ import annotations

import pandas as pd

from scripts.run_scenario import main as scenario_main
from scripts.run_scenario import rank_industry_deltas


def test_ranking_uses_absolute_change_and_excludes_unchanged_or_invalid() -> None:
    deltas = pd.DataFrame(
        {
            "industry_code": [
                "unchanged",
                "fall",
                "rise",
                "tied_fall",
                "missing",
                "invalid",
            ],
            "idiot_index": [0.0, -0.30, 0.20, -0.20, float("nan"), float("inf")],
        }
    )

    ranked = rank_industry_deltas(deltas, 3)

    assert ranked["industry_code"].tolist() == ["fall", "rise", "tied_fall"]
    assert rank_industry_deltas(deltas, 1)["industry_code"].tolist() == ["fall"]
    assert rank_industry_deltas(deltas, 0).empty
    assert len(deltas) == 6  # Ranking must not mutate the original delta records.


def test_negative_shock_displays_affected_industry_not_zero_deltas(capsys) -> None:
    assert scenario_main(["--adjust", "codes=311,gross=-10,materials=8", "--top", "3"]) == 0

    output = capsys.readouterr().out
    assert "Largest absolute Idiot Index changes" in output
    ranking = output.split("Largest absolute Idiot Index changes", 1)[1]
    lines = [line.strip() for line in ranking.splitlines() if line.startswith("  ")]
    assert len(lines) == 1
    assert lines[0].startswith("311 - Food Manufacturing: Idiot Index change -")
    assert "Utilities:" not in ranking


def test_positive_shock_displays_affected_industry(capsys) -> None:
    assert scenario_main(["--adjust", "codes=22,gross=10", "--top", "1"]) == 0

    output = capsys.readouterr().out
    ranking = output.split("Largest absolute Idiot Index changes", 1)[1]
    lines = [line.strip() for line in ranking.splitlines() if line.startswith("  ")]
    assert len(lines) == 1
    assert lines[0].startswith("22 - Utilities: Idiot Index change +")


def test_no_adjustment_reports_no_change_instead_of_irrelevant_ranking(capsys) -> None:
    assert scenario_main(["--top", "3"]) == 0
    output = capsys.readouterr().out
    assert "No nonzero Idiot Index changes" in output
    assert "Largest absolute Idiot Index changes" not in output
