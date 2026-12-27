import { afterEach, describe, expect, it, vi } from "vitest";
import {
  evaluateSample,
  fetchEvaluationExport,
  fetchImportedCsvExport,
  getHealth,
  getMomentum,
  getPublicData,
  importLocalCsv,
  runScenario,
} from "./api";

afterEach(() => vi.unstubAllGlobals());

describe("local Python API contract", () => {
  it("routes health, catalog and encoded momentum requests through the local proxy", async () => {
    const fetch = vi.fn().mockResolvedValue(new Response("{}", { status: 200 }));
    // Each response body is consumed once.
    fetch.mockImplementation(async () => new Response("{}", { status: 200 }));
    vi.stubGlobal("fetch", fetch);
    await getHealth();
    await getPublicData();
    await getMomentum("311111");
    await getMomentum("a/b");
    expect(fetch.mock.calls.map(([path]) => path)).toEqual([
      "/api/health", "/api/v1/meta/public-data",
      "/api/v1/context/momentum/311111?limit=24",
      "/api/v1/context/momentum/a%2Fb?limit=24",
    ]);
  });

  it("requests the bundled sample without provider options or credentials", async () => {
    const fetch = vi.fn(async () => new Response("{}", { status: 200 }));
    vi.stubGlobal("fetch", fetch);
    await evaluateSample(2021);
    expect(fetch).toHaveBeenCalledWith("/api/v1/evaluate", expect.objectContaining({
      method: "POST",
      body: JSON.stringify({ source: "sample", year: 2021, top_n: 10 }),
    }));
  });

  it("passes original records and nonzero adjustments to Python for calculation", async () => {
    const fetch = vi.fn(async () => new Response('{"scenario_summary":{"idiot_index_avg":1.2}}'));
    vi.stubGlobal("fetch", fetch);
    const records = [{ industry_code: "311", gross_output: 100, materials_cost: 50 }];
    const result = await runScenario(records, 5, 8);
    expect(fetch).toHaveBeenCalledWith("/api/v1/scenario", expect.objectContaining({
      method: "POST",
      body: JSON.stringify({
        base_records: records,
        adjustments: [{ gross_output_delta_pct: 5 }, { materials_cost_delta_pct: 8 }],
      }),
    }));
    expect(result.scenario_summary).toEqual({ idiot_index_avg: 1.2 });
  });

  it("sends local CSV bytes only to the Python import route", async () => {
    const fetch = vi.fn<typeof globalThis.fetch>(async () => new Response("{}", { status: 200 }));
    vi.stubGlobal("fetch", fetch);
    const bytes = new TextEncoder().encode("industry_code,industry_name,year,gross_output\n311,Food,2021,100\n");
    const file = {
      name: "analysis.csv",
      arrayBuffer: async () => bytes.buffer,
    };
    await importLocalCsv(file, 2021);
    const [, init] = fetch.mock.calls[0];
    const payload = JSON.parse(String(init?.body));
    expect(fetch.mock.calls[0][0]).toBe("/api/v1/import/csv");
    expect(payload.file_name).toBe("analysis.csv");
    expect(payload.year).toBe(2021);
    expect(payload.content_base64).toBeTruthy();
  });

  it.each(["csv", "csv-lineage", "json", "xlsx"] as const)("requests a single %s download for sample and imported data", async (format) => {
    const fetch = vi.fn<typeof globalThis.fetch>(async () =>
      new Response("payload", {
        status: 200,
        headers: { "Content-Disposition": 'attachment; filename="result.json"' },
      }),
    );
    vi.stubGlobal("fetch", fetch);
    const fileBytes = new TextEncoder().encode("a,b\n1,2\n");
    const file = { name: "analysis.csv", arrayBuffer: async () => fileBytes.buffer };

    const sample = await fetchEvaluationExport(2021, format, "filtered", "manufacturing");
    const imported = await fetchImportedCsvExport(file, 2021, format, "filtered", "311");

    expect(sample.fileName).toBe("result.json");
    expect(imported.fileName).toBe("result.json");
    expect(fetch).toHaveBeenCalledTimes(2);
    expect(fetch.mock.calls[0][0]).toBe(`/api/v1/exports/evaluate/${format}?scope=filtered`);
    expect(fetch.mock.calls[1][0]).toBe(`/api/v1/exports/import/csv/${format}?scope=filtered`);
    expect(JSON.parse(String(fetch.mock.calls[0][1]?.body)).search).toBe("manufacturing");
    expect(JSON.parse(String(fetch.mock.calls[1][1]?.body)).search).toBe("311");
  });

  it("rejects unsuccessful HTTP responses", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("unavailable", { status: 503 })));
    await expect(getHealth()).rejects.toThrow("503");
  });
});
