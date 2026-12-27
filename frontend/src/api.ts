export type IndustryRecord = {
  industry_code?: string;
  industry_name?: string;
  year?: number;
  idiot_index?: number | null;
  health_score?: number | null;
  materials_share_pct?: number | null;
  value_added_pct?: number | null;
  [key: string]: unknown;
};

export type EvaluateFilters = {
  search: string | null;
  top_n: number;
};

export type LineageEnvelope = {
  schema_version?: string;
  source?: string;
  source_kind?: string;
  dataset_id?: string;
  provider?: string | null;
  observation_period?: string;
  retrieval_mode?: string;
  is_sample?: boolean;
  is_official?: boolean;
  calculation_version?: string;
  cache_status?: string;
  transformations?: Array<Record<string, unknown>>;
};

export type EvaluateResponse = {
  source: string;
  year: number;
  filters: EvaluateFilters;
  average_idiot_index: number | null;
  notes: string[];
  leaderboard: IndustryRecord[];
  dataset: {
    full: IndustryRecord[];
    filtered: IndustryRecord[];
  };
  metadata: Record<string, unknown>;
  lineage?: LineageEnvelope | null;
};

export type HealthResponse = {
  status: string;
  service: string;
  version: string;
  components: Array<{
    name?: string;
    status?: string;
    summary?: string;
    [key: string]: unknown;
  }>;
  metadata: Record<string, unknown>;
};

export type PublicDataset = {
  dataset_id?: string;
  agency?: string;
  frequency?: string;
  source_type?: string;
  economic_ground_truth?: boolean;
  implementation_status?: {
    cataloged?: boolean;
    endpoint_verified?: boolean;
    adapter_implemented?: boolean;
    backfill_validated?: boolean;
    listener_validated?: boolean;
    [key: string]: unknown;
  };
  [key: string]: unknown;
};

export type PublicDataResponse = {
  count: number;
  implemented_count: number;
  readiness_complete_count: number;
  roadmap_count?: number;
  datasets: PublicDataset[];
};

export type ScenarioSummary = {
  gross_output_total: number | null;
  materials_cost_total: number | null;
  value_added_total: number | null;
  idiot_index_avg: number | null;
  resilience_score_avg: number | null;
  materials_dependency_ratio_avg: number | null;
  shock_sensitivity_index_avg: number | null;
  health_score_avg: number | null;
};

export type ScenarioResponse = {
  baseline_summary: ScenarioSummary;
  scenario_summary: ScenarioSummary;
  delta_summary: Record<string, number | null>;
  baseline: IndustryRecord[];
  scenario: IndustryRecord[];
  deltas: IndustryRecord[];
  metadata: Record<string, unknown>;
  lineage?: LineageEnvelope | null;
};

export type MomentumMapping = {
  source_family: "bls_ppi" | "bls_ces" | "fed_g17";
  signal_type: string;
  series_id: string;
  published_industry_code: string;
  target_industry_code: string;
  mapping_relationship: "exact" | "broader_published" | "manual_only";
  mapping_level: string;
  registry_label: string;
  official_title: string;
  units: string;
  change_method: "percent_change" | "percentage_point_change";
  seasonal_adjustment: string;
  base_period: string | null;
  source_url: string;
  source_table: string;
  mapping_basis: string;
  historical_coverage: string;
  steward_notes: string[];
};

export type MomentumObservation = {
  source_family: "bls_ppi" | "bls_ces" | "fed_g17";
  signal_type: string;
  series_id: string;
  published_industry_code: string;
  target_industry_code: string;
  mapping_relationship: "exact" | "broader_published" | "manual_only";
  observation_date: string;
  value: number;
  units: string;
  seasonal_adjustment: string;
  base_period: string | null;
  release_period: string;
  source: string;
};

export type MomentumChange = {
  value: number | null;
  method: "percent_change" | "percentage_point_change";
  units: string;
  latest_period: string | null;
  comparison_period: string | null;
  unavailable_reason: string | null;
};

export type MomentumHistory = {
  availability: "available" | "partial" | "unmapped" | "empty_range" | "unavailable";
  mapping: MomentumMapping;
  latest_observation: MomentumObservation | null;
  month_over_month: MomentumChange;
  year_over_year: MomentumChange;
  freshness: {
    state: "current" | "stale" | "unknown";
    as_of: string;
    latest_observation_date: string | null;
    age_days: number | null;
    threshold_days: number;
  };
  observations: MomentumObservation[];
  release_period: string | null;
  limitations: string[];
};

export type MomentumFamily = {
  source_family: "bls_ppi" | "bls_ces" | "fed_g17";
  availability: "available" | "partial" | "unmapped" | "empty_range" | "unavailable";
  histories: MomentumHistory[];
  limitations: string[];
};

export type MomentumResponse = {
  industry_code: string;
  availability: "available" | "partial" | "unmapped" | "empty_range" | "unavailable";
  mapping_relationship: "exact" | "broader_published" | "manual_only" | null;
  families: MomentumFamily[];
  requested_filters: Record<string, unknown>;
  limitations: string[];
};

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!response.ok) {
    const body = await response.text();
    throw new Error(`${response.status} ${response.statusText}: ${body}`);
  }
  return (await response.json()) as T;
}

export function getHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/health");
}

export function getPublicData(): Promise<PublicDataResponse> {
  return requestJson<PublicDataResponse>("/v1/meta/public-data");
}

export function evaluateSample(year: number): Promise<EvaluateResponse> {
  return requestJson<EvaluateResponse>("/v1/evaluate", {
    method: "POST",
    body: JSON.stringify({
      source: "sample",
      year,
      top_n: 10,
    }),
  });
}

export function runScenario(
  baseRecords: IndustryRecord[],
  grossOutputDeltaPct: number,
  materialsCostDeltaPct: number,
): Promise<ScenarioResponse> {
  return requestJson<ScenarioResponse>("/v1/scenario", {
    method: "POST",
    body: JSON.stringify({
      base_records: baseRecords,
      adjustments: [
        { gross_output_delta_pct: grossOutputDeltaPct },
        { materials_cost_delta_pct: materialsCostDeltaPct },
      ],
    }),
  });
}

export function getMomentum(industryCode: string): Promise<MomentumResponse> {
  return requestJson<MomentumResponse>(
    `/v1/context/momentum/${encodeURIComponent(industryCode)}?limit=24`,
  );
}


export type DatasetExportFormat = "csv" | "csv-lineage" | "json" | "xlsx";
export type DatasetExportScope = "full" | "filtered";

export type DownloadArtifact = {
  blob: Blob;
  fileName: string;
};

export type LocalCsvFile = {
  name: string;
  arrayBuffer(): Promise<ArrayBuffer>;
};

function evaluationPayload(year: number, search?: string | null) {
  return {
    source: "sample",
    year,
    search: search?.trim() || null,
    top_n: 100,
  };
}

async function requestDownload(path: string, body: unknown): Promise<DownloadArtifact> {
  const response = await fetch(`/api${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`${response.status} ${response.statusText}: ${detail}`);
  }
  const disposition = response.headers.get("Content-Disposition") ?? "";
  const match = disposition.match(/filename="([^"]+)"/i);
  return {
    blob: await response.blob(),
    fileName: match?.[1] ?? "industry_resilience_download",
  };
}

async function localCsvPayload(
  file: LocalCsvFile,
  year: number,
  search?: string | null,
): Promise<Record<string, unknown>> {
  const bytes = new Uint8Array(await file.arrayBuffer());
  let binary = "";
  for (let offset = 0; offset < bytes.length; offset += 0x8000) {
    binary += String.fromCharCode(...bytes.subarray(offset, offset + 0x8000));
  }
  return {
    file_name: file.name,
    content_base64: btoa(binary),
    year,
    search: search?.trim() || null,
    top_n: 100,
  };
}

export async function importLocalCsv(file: LocalCsvFile, year: number): Promise<EvaluateResponse> {
  return requestJson<EvaluateResponse>("/v1/import/csv", {
    method: "POST",
    body: JSON.stringify(await localCsvPayload(file, year)),
  });
}

export async function fetchEvaluationExport(
  year: number,
  exportFormat: DatasetExportFormat,
  scope: DatasetExportScope,
  search?: string | null,
): Promise<DownloadArtifact> {
  return requestDownload(
    `/v1/exports/evaluate/${exportFormat}?scope=${encodeURIComponent(scope)}`,
    evaluationPayload(year, search),
  );
}

export async function fetchImportedCsvExport(
  file: LocalCsvFile,
  year: number,
  exportFormat: DatasetExportFormat,
  scope: DatasetExportScope,
  search?: string | null,
): Promise<DownloadArtifact> {
  return requestDownload(
    `/v1/exports/import/csv/${exportFormat}?scope=${encodeURIComponent(scope)}`,
    await localCsvPayload(file, year, search),
  );
}
