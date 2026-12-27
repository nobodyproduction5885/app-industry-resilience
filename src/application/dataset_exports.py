"""Deterministic dataset exports for local workstation/API consumers."""

from __future__ import annotations

import io
import json
from dataclasses import dataclass
from typing import Literal

import pandas as pd

from src.application.lineage_exports import (
    ExportScope,
    build_csv_lineage_companion,
    build_json_export_document,
    build_xlsx_lineage_rows,
)

DatasetExportFormat = Literal["csv", "csv-lineage", "json", "xlsx"]


@dataclass(frozen=True)
class DatasetExportArtifact:
    """One materialized dataset export."""

    file_name: str
    mime: str
    data: bytes


def build_dataset_export(
    frame: pd.DataFrame,
    *,
    export_format: DatasetExportFormat,
    scope: ExportScope,
    base_name: str,
) -> DatasetExportArtifact:
    """Serialize frame through the shared lineage-aware export contract."""

    stem = _safe_stem(base_name)
    suffix = scope

    if export_format == "csv":
        buffer = io.StringIO(newline="")
        frame.to_csv(buffer, index=False, lineterminator="\n")
        return DatasetExportArtifact(
            file_name=f"{stem}_{suffix}.csv",
            mime="text/csv; charset=utf-8",
            data=buffer.getvalue().encode("utf-8"),
        )

    if export_format == "csv-lineage":
        return DatasetExportArtifact(
            file_name=f"{stem}_{suffix}.lineage.json",
            mime="application/json",
            data=build_csv_lineage_companion(frame, scope=scope),
        )

    if export_format == "json":
        payload = build_json_export_document(frame, scope=scope)
        data = (
            json.dumps(
                payload,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            )
            + "\n"
        ).encode("utf-8")
        return DatasetExportArtifact(
            file_name=f"{stem}_{suffix}.json",
            mime="application/json",
            data=data,
        )

    if export_format == "xlsx":
        workbook_buffer = io.BytesIO()
        with pd.ExcelWriter(
            workbook_buffer,
            engine="xlsxwriter",
            engine_kwargs={"options": {"strings_to_formulas": False, "strings_to_urls": False}},
        ) as writer:
            frame.to_excel(writer, index=False, sheet_name="Cost Structure")
            lineage_rows = build_xlsx_lineage_rows(frame, scope=scope)
            pd.DataFrame(lineage_rows, columns=["field", "value"]).to_excel(
                writer,
                index=False,
                sheet_name="Lineage",
            )
        return DatasetExportArtifact(
            file_name=f"{stem}_{suffix}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            data=workbook_buffer.getvalue(),
        )

    raise ValueError(f"Unsupported export format: {export_format}")


def _safe_stem(value: str) -> str:
    safe = "".join(
        character for character in value if character.isalnum() or character in {"-", "_"}
    )
    return safe or "industry_resilience"


__all__ = ["DatasetExportArtifact", "DatasetExportFormat", "build_dataset_export"]
