import { describe, expect, it } from "vitest";
import { formatCell, formatNumber, formatPercent } from "./format";

describe("formatNumber", () => {
  it("formats finite numbers and hides missing values", () => {
    expect(formatNumber(1.234, 2)).toBe("1.23");
    expect(formatNumber(null)).toBe("—");
    expect(formatNumber(Number.NaN)).toBe("—");
  });
});

describe("formatPercent", () => {
  it("adds a percent suffix", () => {
    expect(formatPercent(12.34)).toBe("12.3%");
  });
});

describe("formatCell", () => {
  it("renders years as calendar labels and metrics as numbers", () => {
    expect(formatCell(2021, "year")).toBe("2021");
    expect(formatCell(1.234, "idiot_index")).toBe("1.23");
    expect(formatCell(null, "year")).toBe("—");
    expect(formatCell("311111", "industry_code")).toBe("311111");
  });
});
