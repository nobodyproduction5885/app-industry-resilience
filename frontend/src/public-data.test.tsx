import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { PublicDataTable } from "./App";
import type { PublicDataResponse } from "./api";

const catalog: PublicDataResponse = {
  count: 2,
  implemented_count: 1,
  readiness_complete_count: 1,
  datasets: [
    {
      dataset_id: "bls_ppi_monthly",
      agency: "U.S. Bureau of Labor Statistics",
      frequency: "monthly",
      implementation_status: {
        cataloged: true,
        endpoint_verified: true,
        adapter_implemented: true,
        backfill_validated: true,
        listener_validated: true,
      },
    },
    {
      dataset_id: "census_m3_monthly",
      agency: "U.S. Census Bureau",
      frequency: "monthly",
      implementation_status: {
        cataloged: true,
        endpoint_verified: false,
        adapter_implemented: false,
        backfill_validated: false,
        listener_validated: false,
      },
    },
  ],
};

describe("public-data diagnostics", () => {
  it("renders readiness from the five flags actually returned by the API", () => {
    const markup = renderToStaticMarkup(<PublicDataTable data={catalog} />);
    expect(markup).toContain("<td>monthly</td><td>Yes</td><td>Yes</td>");
    expect(markup).toContain("<td>monthly</td><td>No</td><td>No</td>");
  });

  it("keeps private or unknown metadata out of the rendered table", () => {
    const data = {
      ...catalog,
      datasets: [{ ...catalog.datasets[0], local_metadata: "PRIVATE_METADATA_SENTINEL" }],
    };
    expect(renderToStaticMarkup(<PublicDataTable data={data} />))
      .not.toContain("PRIVATE_METADATA_SENTINEL");
  });

  it.each([
    "cataloged",
    "endpoint_verified",
    "adapter_implemented",
    "backfill_validated",
    "listener_validated",
  ])("does not mark readiness complete when %s is false", (flag) => {
    const data = {
      ...catalog,
      datasets: [{
        ...catalog.datasets[0],
        implementation_status: { ...catalog.datasets[0].implementation_status, [flag]: false },
      }],
    };
    expect(renderToStaticMarkup(<PublicDataTable data={data} />))
      .toContain("<td>No</td></tr>");
  });
});
