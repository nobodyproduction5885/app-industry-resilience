import { useEffect, useMemo, useState, type ReactNode } from "react";
import {
  evaluateSample,
  fetchEvaluationExport,
  fetchImportedCsvExport,
  getHealth,
  getMomentum,
  getPublicData,
  importLocalCsv,
  runScenario,
  type DatasetExportFormat,
  type DownloadArtifact,
  type EvaluateResponse,
  type HealthResponse,
  type IndustryRecord,
  type LocalCsvFile,
  type MomentumFamily,
  type MomentumHistory,
  type MomentumResponse,
  type PublicDataResponse,
  type ScenarioResponse,
  type ScenarioSummary,
} from "./api";
import { formatCell, formatNumber, formatPercent } from "./format";
import {
  changeDisplay,
  filterAndSortRecords,
  humanize,
  isPublicDatasetReady,
  naicsLevelLabel,
  sourceFamilyLabel,
  type ExploreSort,
} from "./presentation";
import { nativeDesktopAvailable, openNativeCsv, saveNativeArtifact } from "./native";

const tabs = [
  "Overview",
  "Explore",
  "Compare",
  "Scenario Lab",
  "Industry Momentum",
  "Diagnostics",
] as const;

type Tab = (typeof tabs)[number];
const EXPLORE_PAGE_SIZE = 20;

function App() {
  const [tab, setTab] = useState<Tab>("Overview");
  const [year, setYear] = useState(2021);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [publicData, setPublicData] = useState<PublicDataResponse | null>(null);
  const [evaluation, setEvaluation] = useState<EvaluateResponse | null>(null);
  const [importedCsv, setImportedCsv] = useState<LocalCsvFile | null>(null);
  const [scenario, setScenario] = useState<ScenarioResponse | null>(null);
  const [momentum, setMomentum] = useState<MomentumResponse | null>(null);
  const [momentumCode, setMomentumCode] = useState("311111");
  const [grossDelta, setGrossDelta] = useState(-10);
  const [materialsDelta, setMaterialsDelta] = useState(8);
  const [compareA, setCompareA] = useState("");
  const [compareB, setCompareB] = useState("");
  const [exploreQuery, setExploreQuery] = useState("");
  const [exploreSort, setExploreSort] = useState<ExploreSort>("idiot-desc");
  const [explorePage, setExplorePage] = useState(1);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const nativeDesktop = useMemo(nativeDesktopAvailable, []);

  async function loadWorkspace(nextYear = year) {
    setBusy(true);
    setError(null);
    try {
      const [nextHealth, nextPublicData, nextEvaluation] = await Promise.all([
        getHealth(),
        getPublicData(),
        evaluateSample(nextYear),
      ]);
      setHealth(nextHealth);
      setPublicData(nextPublicData);
      setEvaluation(nextEvaluation);
      setImportedCsv(null);
      setScenario(null);
      setExplorePage(1);
      const records = nextEvaluation.dataset.filtered;
      if (!compareA && records[0]?.industry_code) {
        setCompareA(String(records[0].industry_code));
      }
      if (!compareB && records[1]?.industry_code) {
        setCompareB(String(records[1].industry_code));
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : String(cause));
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    void loadWorkspace(2021);
    // Bootstrap once from the bundled offline sample.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const records = evaluation?.dataset.filtered ?? [];
  const compareRecords = useMemo(() => {
    const byCode = new Map(records.map((row) => [String(row.industry_code ?? ""), row]));
    return [byCode.get(compareA), byCode.get(compareB)].filter(Boolean) as IndustryRecord[];
  }, [compareA, compareB, records]);

  const exploreRows = useMemo(
    () => filterAndSortRecords(records, exploreQuery, exploreSort),
    [records, exploreQuery, exploreSort],
  );
  const explorePages = Math.max(1, Math.ceil(exploreRows.length / EXPLORE_PAGE_SIZE));
  const safeExplorePage = Math.min(explorePage, explorePages);
  const pagedExploreRows = exploreRows.slice(
    (safeExplorePage - 1) * EXPLORE_PAGE_SIZE,
    safeExplorePage * EXPLORE_PAGE_SIZE,
  );

  async function executeScenario() {
    if (!evaluation) return;
    setBusy(true);
    setError(null);
    try {
      setScenario(
        await runScenario(evaluation.dataset.full, Number(grossDelta), Number(materialsDelta)),
      );
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : String(cause));
    } finally {
      setBusy(false);
    }
  }

  function applyImportedEvaluation(nextEvaluation: EvaluateResponse, file: LocalCsvFile) {
    setEvaluation(nextEvaluation);
    setImportedCsv(file);
    setYear(nextEvaluation.year);
    setScenario(null);
    setMomentum(null);
    setExploreQuery("");
    setExplorePage(1);
    const nextRecords = nextEvaluation.dataset.filtered;
    setCompareA(String(nextRecords[0]?.industry_code ?? ""));
    setCompareB(String(nextRecords[1]?.industry_code ?? nextRecords[0]?.industry_code ?? ""));
  }

  async function loadLocalCsv(file: LocalCsvFile | null) {
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      applyImportedEvaluation(await importLocalCsv(file, year), file);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : String(cause));
    } finally {
      setBusy(false);
    }
  }

  async function chooseNativeCsv() {
    setError(null);
    try {
      const file = await openNativeCsv();
      if (file) await loadLocalCsv(file);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : String(cause));
    }
  }

  async function downloadCurrentData(format: DatasetExportFormat) {
    if (!evaluation) return;
    setBusy(true);
    setError(null);
    try {
      const fetchArtifact = (requestedFormat: DatasetExportFormat) =>
        importedCsv
          ? fetchImportedCsvExport(importedCsv, year, requestedFormat, "filtered", exploreQuery)
          : fetchEvaluationExport(year, requestedFormat, "filtered", exploreQuery);

      const artifact = await fetchArtifact(format);
      const nativeOutcome = await saveNativeArtifact(artifact);
      if (nativeOutcome === "unavailable") {
        // Browser-local mode retains the accepted download behavior.
        triggerDownload(artifact);
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : String(cause));
    } finally {
      setBusy(false);
    }
  }

  async function loadMomentum() {
    setBusy(true);
    setError(null);
    try {
      setMomentum(await getMomentum(momentumCode.trim()));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : String(cause));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="workstation">
      <aside className="sidebar">
        <div>
          <p className="eyebrow">LOCAL · PRIVATE · ANALYTICAL</p>
          <h1>Industry Resilience</h1>
          <p className="muted">Windows-first local workstation</p>
        </div>
        <nav aria-label="Workstation sections">
          {tabs.map((item) => (
            <button
              className={tab === item ? "nav-button active" : "nav-button"}
              key={item}
              onClick={() => setTab(item)}
              type="button"
            >
              {item}
            </button>
          ))}
        </nav>
        <div className="status-card">
          <span className={health?.status === "pass" ? "dot ok" : "dot"} />
          <div>
            <strong>Local API</strong>
            <p>{health ? `${health.status} · v${health.version}` : "connecting…"}</p>
          </div>
        </div>
      </aside>

      <main className="main">
        <header className="toolbar">
          <div>
            <p className="eyebrow">
              {evaluation?.lineage?.source === "user-upload" ? "LOCAL CSV" : "BUNDLED SAMPLE"}
            </p>
            <h2>{tab}</h2>
          </div>
          <div className="toolbar-actions">
            <label>
              Year
              <input
                min={2000}
                max={2100}
                onChange={(event) => setYear(Number(event.target.value))}
                type="number"
                value={year}
              />
            </label>
            <button disabled={busy} onClick={() => void loadWorkspace(year)} type="button">
              {busy ? "Working…" : importedCsv ? "Use sample" : "Reload"}
            </button>
          </div>
        </header>

        {error && <div className="error-banner">{error}</div>}

        {tab === "Overview" && (
          <section className="stack">
            <div className="metric-grid">
              <Metric label="API" value={health?.status ?? "—"} />
              <Metric
                label="Average output / cost"
                value={formatNumber(evaluation?.average_idiot_index)}
              />
              <Metric label="Industries" value={String(records.length)} />
              <Metric
                label="Validated public datasets"
                value={String(publicData?.readiness_complete_count ?? "—")}
              />
            </div>
            <Disclosure>
              <strong>Source:</strong>{" "}
              {evaluation?.lineage?.source === "user-upload"
                ? "local CSV · validated in Python · filename not retained by the API"
                : "bundled offline sample"}{" "}
              · <strong>Year:</strong> {evaluation?.year ?? year} · <strong>Rows:</strong>{" "}
              {records.length}. Values are computed by the Python <code>/v1</code> API; the browser
              does not recompute analytical formulas.
            </Disclosure>
            <Panel title="Top industries">
              <DataTable rows={evaluation?.leaderboard ?? []} />
            </Panel>
            <Panel title="Interpretation notes">
              <ul className="notes">
                {(evaluation?.notes ?? []).map((note) => (
                  <li key={note}>{note}</li>
                ))}
              </ul>
            </Panel>
          </section>
        )}

        {tab === "Explore" && (
          <section className="stack">
            <div className="filter-bar">
              <label className="grow">
                Search industry code or name
                <input
                  onChange={(event) => {
                    setExploreQuery(event.target.value);
                    setExplorePage(1);
                  }}
                  placeholder="e.g. 311 or manufacturing"
                  type="search"
                  value={exploreQuery}
                />
              </label>
              <label>
                Sort
                <select
                  onChange={(event) => {
                    setExploreSort(event.target.value as ExploreSort);
                    setExplorePage(1);
                  }}
                  value={exploreSort}
                >
                  <option value="idiot-desc">Output / cost · high to low</option>
                  <option value="idiot-asc">Output / cost · low to high</option>
                  <option value="name-asc">Industry name</option>
                  <option value="code-asc">Industry code</option>
                </select>
              </label>
            </div>
            <Disclosure>
              Showing {exploreRows.length} of {records.length} API-returned records. Search and sort
              are presentation-only and do not change the underlying calculations.
            </Disclosure>
            <Panel title="Local data & exports">
              <div className="data-tools">
                {nativeDesktop ? (
                  <div className="file-picker">
                    <span className="tool-label">Import local CSV</span>
                    <button disabled={busy} onClick={() => void chooseNativeCsv()} type="button">
                      Choose CSV…
                    </button>
                  </div>
                ) : (
                  <label className="file-picker">
                    Import local CSV
                    <input
                      accept=".csv,text/csv"
                      disabled={busy}
                      onChange={(event) => void loadLocalCsv(event.target.files?.[0] ?? null)}
                      type="file"
                    />
                  </label>
                )}
                <div>
                  <span className="tool-label">Export current view</span>
                  <div className="button-row">
                    <button disabled={busy || !evaluation} onClick={() => void downloadCurrentData("csv")} type="button">
                      CSV
                    </button>
                    <button disabled={busy || !evaluation} onClick={() => void downloadCurrentData("csv-lineage")} type="button">
                      CSV lineage
                    </button>
                    <button disabled={busy || !evaluation} onClick={() => void downloadCurrentData("json")} type="button">
                      JSON
                    </button>
                    <button disabled={busy || !evaluation} onClick={() => void downloadCurrentData("xlsx")} type="button">
                      Excel
                    </button>
                  </div>
                </div>
              </div>
              <p className="muted tool-note">
                Imports are parsed, validated, normalized, and evaluated in Python. Export buttons
                call Python lineage-aware serializers. For CSV, save both CSV and CSV lineage.
                The current search filter is applied to exported rows.
                {nativeDesktop
                  ? " Native dialogs keep selected filesystem paths inside the desktop shell."
                  : ""}
              </p>
            </Panel>
            <Panel title="Current dataset">
              <DataTable rows={pagedExploreRows} />
              <div className="pager" aria-label="Explore pagination">
                <button
                  className="secondary"
                  disabled={safeExplorePage <= 1}
                  onClick={() => setExplorePage((value) => Math.max(1, value - 1))}
                  type="button"
                >
                  Previous
                </button>
                <span>
                  Page {safeExplorePage} of {explorePages}
                </span>
                <button
                  className="secondary"
                  disabled={safeExplorePage >= explorePages}
                  onClick={() => setExplorePage((value) => Math.min(explorePages, value + 1))}
                  type="button"
                >
                  Next
                </button>
              </div>
            </Panel>
          </section>
        )}

        {tab === "Compare" && (
          <section className="stack">
            <div className="compare-controls">
              <IndustrySelect
                label="First industry"
                records={records}
                value={compareA}
                onChange={setCompareA}
              />
              <IndustrySelect
                label="Second industry"
                records={records}
                value={compareB}
                onChange={setCompareB}
              />
            </div>
            <Disclosure>
              Comparison values are returned by the Python API for the current dataset/year. The UI
              does not manufacture a browser-side benchmark or combine unlike aggregation levels.
              Each card identifies the published NAICS level.
            </Disclosure>
            <div className="compare-grid">
              {compareRecords.map((row) => (
                <article className="compare-card" key={String(row.industry_code)}>
                  <p className="eyebrow">
                    {String(row.industry_code ?? "")} · {naicsLevelLabel(row.industry_code)}
                  </p>
                  <h3>{String(row.industry_name ?? "Unknown industry")}</h3>
                  <dl>
                    <dt>Output / cost</dt>
                    <dd>{formatNumber(row.idiot_index)}</dd>
                    <dt>Health score</dt>
                    <dd>{formatNumber(row.health_score, 1)}</dd>
                    <dt>Materials share</dt>
                    <dd>{formatPercent(row.materials_share_pct)}</dd>
                    <dt>Value added</dt>
                    <dd>{formatPercent(row.value_added_pct)}</dd>
                  </dl>
                </article>
              ))}
            </div>
          </section>
        )}

        {tab === "Scenario Lab" && (
          <section className="stack">
            <div className="scenario-controls">
              <label>
                Gross output Δ %
                <input
                  disabled={busy}
                  onChange={(event) => {
                    setGrossDelta(Number(event.target.value));
                    setScenario(null);
                  }}
                  type="number"
                  value={grossDelta}
                />
              </label>
              <label>
                Materials cost Δ %
                <input
                  disabled={busy}
                  onChange={(event) => {
                    setMaterialsDelta(Number(event.target.value));
                    setScenario(null);
                  }}
                  type="number"
                  value={materialsDelta}
                />
              </label>
              <button
                disabled={busy || !evaluation}
                onClick={() => void executeScenario()}
                type="button"
              >
                Run sensitivity
              </button>
              <button
                className="secondary"
                disabled={busy}
                onClick={() => {
                  setGrossDelta(0);
                  setMaterialsDelta(0);
                  setScenario(null);
                }}
                type="button"
              >
                Reset
              </button>
            </div>
            <Disclosure>
              Independent arithmetic sensitivity only. Adjustments may break accounting identities
              and are not a causal or macroeconomic forecast.
            </Disclosure>
            {scenario ? (
              <>
                <div className="summary-pair">
                  <ScenarioSummaryCard title="Baseline" summary={scenario.baseline_summary} />
                  <ScenarioSummaryCard title="Scenario" summary={scenario.scenario_summary} />
                </div>
                <Panel title="Aggregate change">
                  <KeyValueGrid values={scenario.delta_summary} />
                </Panel>
                <Panel title="Industry deltas">
                  <DataTable rows={scenario.deltas.slice(0, 25)} />
                </Panel>
              </>
            ) : (
              <Panel title="Scenario result">
                <p className="muted">Run a sensitivity to compare baseline and scenario summaries.</p>
              </Panel>
            )}
          </section>
        )}

        {tab === "Industry Momentum" && (
          <section className="stack">
            <div className="momentum-controls">
              <label>
                Six-digit NAICS
                <input
                  inputMode="numeric"
                  maxLength={6}
                  onChange={(event) => setMomentumCode(event.target.value)}
                  value={momentumCode}
                />
              </label>
              <button disabled={busy} onClick={() => void loadMomentum()} type="button">
                Load context
              </button>
            </div>
            <Disclosure>
              Monthly context is snapshot-backed and never feeds annual ratios, rankings, Scenario
              Lab, or composite scores. Mapping scope and source-family availability stay explicit.
            </Disclosure>
            {momentum ? (
              <MomentumView momentum={momentum} />
            ) : (
              <Panel title="Prices · Employment · Production & Capacity">
                <p className="muted">Load a reviewed six-digit mapping such as 311111.</p>
              </Panel>
            )}
          </section>
        )}

        {tab === "Diagnostics" && (
          <section className="stack">
            <Disclosure>
              Diagnostics shows bounded operational status only. Raw local metadata, cache paths,
              and full internal payloads are intentionally omitted from this UI.
            </Disclosure>
            <Panel title="Local health">
              <div className="health-list">
                {(health?.components ?? []).map((component, index) => (
                  <article className="health-row" key={String(component.name ?? index)}>
                    <div>
                      <strong>{String(component.name ?? "component")}</strong>
                      <p>{String(component.summary ?? "No summary")}</p>
                    </div>
                    <span className={`badge ${String(component.status ?? "unknown")}`}>
                      {String(component.status ?? "unknown")}
                    </span>
                  </article>
                ))}
              </div>
            </Panel>
            <Panel title="Public-data readiness">
              <div className="diagnostic-metrics">
                <Metric label="Cataloged" value={String(publicData?.count ?? "—")} />
                <Metric label="Implemented" value={String(publicData?.implemented_count ?? "—")} />
                <Metric
                  label="Readiness complete"
                  value={String(publicData?.readiness_complete_count ?? "—")}
                />
              </div>
              <PublicDataTable data={publicData} />
            </Panel>
            <Panel title="Current analytical provenance">
              <ProvenanceView evaluation={evaluation} />
            </Panel>
          </section>
        )}
      </main>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <article className="metric-card">
      <p>{label}</p>
      <strong>{value}</strong>
    </article>
  );
}

function Disclosure({ children }: { children: ReactNode }) {
  return <div className="disclosure">{children}</div>;
}

function Panel({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="panel">
      <h3>{title}</h3>
      {children}
    </section>
  );
}

function ScenarioSummaryCard({ title, summary }: { title: string; summary: ScenarioSummary }) {
  return (
    <article className="compare-card">
      <p className="eyebrow">{title}</p>
      <dl>
        <dt>Gross output</dt>
        <dd>{formatNumber(summary.gross_output_total, 0)}</dd>
        <dt>Materials cost</dt>
        <dd>{formatNumber(summary.materials_cost_total, 0)}</dd>
        <dt>Average output / cost</dt>
        <dd>{formatNumber(summary.idiot_index_avg)}</dd>
        <dt>Average health score</dt>
        <dd>{formatNumber(summary.health_score_avg, 1)}</dd>
      </dl>
    </article>
  );
}

function KeyValueGrid({ values }: { values: Record<string, number | null> }) {
  return (
    <dl className="key-value-grid">
      {Object.entries(values).map(([key, value]) => (
        <div key={key}>
          <dt>{humanize(key)}</dt>
          <dd>{formatNumber(value)}</dd>
        </div>
      ))}
    </dl>
  );
}

function MomentumView({ momentum }: { momentum: MomentumResponse }) {
  return (
    <section className="stack">
      <div className="metric-grid compact">
        <Metric label="Industry" value={momentum.industry_code} />
        <Metric label="Availability" value={humanize(momentum.availability)} />
        <Metric
          label="Mapping scope"
          value={momentum.mapping_relationship ? humanize(momentum.mapping_relationship) : "—"}
        />
        <Metric label="Source families" value={String(momentum.families.length)} />
      </div>
      {momentum.families.map((family) => (
        <MomentumFamilyPanel family={family} key={family.source_family} />
      ))}
      {momentum.limitations.length > 0 && (
        <Panel title="Context limitations">
          <ul className="notes">
            {momentum.limitations.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </Panel>
      )}
    </section>
  );
}

function MomentumFamilyPanel({ family }: { family: MomentumFamily }) {
  return (
    <Panel title={sourceFamilyLabel(family.source_family)}>
      <div className="family-header">
        <span className={`badge ${family.availability}`}>{humanize(family.availability)}</span>
        <span>{family.histories.length} reviewed series</span>
      </div>
      <div className="signal-grid">
        {family.histories.map((history) => (
          <MomentumSignalCard history={history} key={history.mapping.series_id} />
        ))}
      </div>
    </Panel>
  );
}

function MomentumSignalCard({ history }: { history: MomentumHistory }) {
  const latest = history.latest_observation;
  return (
    <article className="signal-card">
      <div className="signal-heading">
        <div>
          <p className="eyebrow">{humanize(history.mapping.signal_type)}</p>
          <h4>{history.mapping.registry_label}</h4>
        </div>
        <span className={`badge ${history.availability}`}>
          {humanize(history.availability)}
        </span>
      </div>
      <p className="mapping-note">
        {humanize(history.mapping.mapping_relationship)} · published{" "}
        {history.mapping.published_industry_code}
      </p>
      <div className="signal-metrics">
        <div>
          <span>Latest</span>
          <strong>
            {latest ? `${formatNumber(latest.value)} ${latest.units}` : "Unavailable"}
          </strong>
          <small>{latest?.observation_date ?? "—"}</small>
        </div>
        <div>
          <span>MoM</span>
          <strong>{changeDisplay(history.month_over_month)}</strong>
          <small>{history.month_over_month.latest_period ?? "—"}</small>
        </div>
        <div>
          <span>YoY</span>
          <strong>{changeDisplay(history.year_over_year)}</strong>
          <small>{history.year_over_year.latest_period ?? "—"}</small>
        </div>
        <div>
          <span>Freshness</span>
          <strong>{humanize(history.freshness.state)}</strong>
          <small>
            {history.freshness.age_days === null ? "Age unknown" : `${history.freshness.age_days}d old`}
          </small>
        </div>
      </div>
    </article>
  );
}

function IndustrySelect({
  label,
  records,
  value,
  onChange,
}: {
  label: string;
  records: IndustryRecord[];
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label>
      {label}
      <select onChange={(event) => onChange(event.target.value)} value={value}>
        {records.map((row) => {
          const code = String(row.industry_code ?? "");
          return (
            <option key={code} value={code}>
              {code} · {String(row.industry_name ?? "")}
            </option>
          );
        })}
      </select>
    </label>
  );
}

function ProvenanceView({ evaluation }: { evaluation: EvaluateResponse | null }) {
  const lineage = evaluation?.lineage;
  if (!lineage) {
    return <p className="muted">No typed lineage is available for the current dataset.</p>;
  }
  const transformations = lineage.transformations ?? [];
  return (
    <div className="provenance-grid">
      <div>
        <span>Source</span>
        <strong>{lineage.source ?? evaluation?.source ?? "—"}</strong>
      </div>
      <div>
        <span>Dataset</span>
        <strong>{lineage.dataset_id ?? "—"}</strong>
      </div>
      <div>
        <span>Provider</span>
        <strong>{lineage.provider ?? "—"}</strong>
      </div>
      <div>
        <span>Observation period</span>
        <strong>{lineage.observation_period ?? String(evaluation?.year ?? "—")}</strong>
      </div>
      <div>
        <span>Retrieval</span>
        <strong>{lineage.retrieval_mode ? humanize(lineage.retrieval_mode) : "—"}</strong>
      </div>
      <div>
        <span>Cache</span>
        <strong>{lineage.cache_status ? humanize(lineage.cache_status) : "—"}</strong>
      </div>
      <div>
        <span>Sample</span>
        <strong>{lineage.is_sample === undefined ? "—" : lineage.is_sample ? "Yes" : "No"}</strong>
      </div>
      <div>
        <span>Official</span>
        <strong>{lineage.is_official === undefined ? "—" : lineage.is_official ? "Yes" : "No"}</strong>
      </div>
      <div className="provenance-wide">
        <span>Transformations</span>
        <strong>
          {transformations.length
            ? transformations
                .map((step) => String(step.name ?? "transformation"))
                .join(" → ")
            : "None recorded"}
        </strong>
      </div>
    </div>
  );
}

export function PublicDataTable({ data }: { data: PublicDataResponse | null }) {
  const datasets = data?.datasets ?? [];
  if (!datasets.length) return <p className="muted">No catalog entries available.</p>;
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Dataset</th>
            <th>Agency</th>
            <th>Frequency</th>
            <th>Adapter</th>
            <th>Ready</th>
          </tr>
        </thead>
        <tbody>
          {datasets.map((dataset, index) => (
            <tr key={String(dataset.dataset_id ?? index)}>
              <td>{String(dataset.dataset_id ?? "—")}</td>
              <td>{String(dataset.agency ?? "—")}</td>
              <td>{String(dataset.frequency ?? "—")}</td>
              <td>{dataset.implementation_status?.adapter_implemented ? "Yes" : "No"}</td>
              <td>{isPublicDatasetReady(dataset.implementation_status) ? "Yes" : "No"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function DataTable({ rows }: { rows: IndustryRecord[] }) {
  if (!rows.length) return <p className="muted">No rows available.</p>;
  const preferred = [
    "industry_code",
    "industry_name",
    "year",
    "idiot_index",
    "health_score",
    "materials_share_pct",
    "value_added_pct",
  ];
  const available = new Set(rows.flatMap((row) => Object.keys(row)));
  const columns = preferred.filter((column) => available.has(column));
  const fallback = Object.keys(rows[0] ?? {}).slice(0, 7);
  const shown = columns.length ? columns : fallback;

  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            {shown.map((column) => (
              <th key={column}>{column.replaceAll("_", " ")}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={String(row.industry_code ?? index)}>
              {shown.map((column) => (
                <td key={column}>{formatCell(row[column], column)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function triggerDownload(artifact: DownloadArtifact) {
  const url = URL.createObjectURL(artifact.blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = artifact.fileName;
  anchor.style.display = "none";
  document.body.append(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

export default App;
