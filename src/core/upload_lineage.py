"""Privacy-safe lineage helpers for local imported datasets."""

from __future__ import annotations

from datetime import UTC, datetime

import pandas as pd

from .lineage import LineageStep, attach_lineage, build_lineage, lineage_from_dataframe


def attach_uploaded_file_lineage(
    frame: pd.DataFrame,
    *,
    acquired_at: datetime | None = None,
) -> pd.DataFrame:
    """Attach generic upload lineage without exposing a user-provided filename."""

    if lineage_from_dataframe(frame) is not None:
        return frame

    lineage = build_lineage(
        source="user-upload",
        source_kind="uploaded_file",
        dataset_id="user-upload",
        observation_period=_upload_observation_period(frame),
        acquired_at=acquired_at or datetime.now(UTC),
        retrieval_mode="upload",
        is_sample=False,
        is_official=False,
        transformations=(
            LineageStep(
                name="source_load",
                details={"record_count": len(frame)},
            ),
        ),
    )
    return attach_lineage(frame, lineage)


def _upload_observation_period(frame: pd.DataFrame) -> str:
    if "year" not in frame.columns:
        return "unknown"
    years = pd.to_numeric(frame["year"], errors="coerce").dropna().astype("int64").unique()
    if len(years) == 1:
        return str(int(years[0]))
    if len(years) > 1:
        return "mixed"
    return "unknown"


__all__ = ["attach_uploaded_file_lineage"]
