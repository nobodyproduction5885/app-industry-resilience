import { describe, expect, it } from "vitest";
import { changeDisplay, filterAndSortRecords, naicsLevelLabel, sourceFamilyLabel } from "./presentation";
import type { IndustryRecord, MomentumChange } from "./api";

const rows: IndustryRecord[] = [
  { industry_code: "311", industry_name: "Food Manufacturing", idiot_index: 1.64 },
  { industry_code: "22", industry_name: "Utilities", idiot_index: 2.96 },
  { industry_code: "325", industry_name: "Chemical Manufacturing", idiot_index: 2.28 },
];

describe("filterAndSortRecords", () => {
  it("filters by code or name and sorts deterministically", () => {
    expect(filterAndSortRecords(rows, "manufacturing", "idiot-desc").map((row) => row.industry_code))
      .toEqual(["325", "311"]);
    expect(filterAndSortRecords(rows, "", "name-asc").map((row) => row.industry_code))
      .toEqual(["325", "311", "22"]);
  });
});

describe("presentation labels", () => {
  it("labels NAICS aggregation levels and source families", () => {
    expect(naicsLevelLabel("22")).toBe("Sector");
    expect(naicsLevelLabel("311111")).toBe("National industry");
    expect(sourceFamilyLabel("fed_g17")).toContain("Federal Reserve");
  });

  it("renders percent and percentage-point changes", () => {
    const pct: MomentumChange = {
      value: 1.25,
      method: "percent_change",
      units: "%",
      latest_period: "2026-06",
      comparison_period: "2026-05",
      unavailable_reason: null,
    };
    const pp = { ...pct, value: -0.5, method: "percentage_point_change" as const };
    expect(changeDisplay(pct)).toBe("+1.25%");
    expect(changeDisplay(pp)).toBe("-0.50 pp");
  });
});
