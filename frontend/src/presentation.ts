import type { IndustryRecord, MomentumChange, PublicDataset } from "./api";

export function isPublicDatasetReady(status: PublicDataset["implementation_status"]): boolean {
  // The API serializes these flags, not its readiness_complete Python property.
  return [
    status?.cataloged,
    status?.endpoint_verified,
    status?.adapter_implemented,
    status?.backfill_validated,
    status?.listener_validated,
  ].every((complete) => complete === true);
}

export type ExploreSort = "idiot-desc" | "idiot-asc" | "name-asc" | "code-asc";

export function filterAndSortRecords(
  records: IndustryRecord[],
  query: string,
  sort: ExploreSort,
): IndustryRecord[] {
  const needle = query.trim().toLowerCase();
  const filtered = needle
    ? records.filter((record) => {
        const code = String(record.industry_code ?? "").toLowerCase();
        const name = String(record.industry_name ?? "").toLowerCase();
        return code.includes(needle) || name.includes(needle);
      })
    : records.slice();

  return filtered.sort((left, right) => {
    if (sort === "name-asc") {
      return String(left.industry_name ?? "").localeCompare(String(right.industry_name ?? ""));
    }
    if (sort === "code-asc") {
      return String(left.industry_code ?? "").localeCompare(String(right.industry_code ?? ""), undefined, {
        numeric: true,
      });
    }
    const a = typeof left.idiot_index === "number" ? left.idiot_index : Number.NEGATIVE_INFINITY;
    const b = typeof right.idiot_index === "number" ? right.idiot_index : Number.NEGATIVE_INFINITY;
    return sort === "idiot-asc" ? a - b : b - a;
  });
}

export function naicsLevelLabel(code: unknown): string {
  const text = String(code ?? "").trim();
  if (/^\d{2}$/.test(text) || /^\d{2}-\d{2}$/.test(text)) return "Sector";
  if (/^\d{3}$/.test(text)) return "Subsector";
  if (/^\d{4}$/.test(text)) return "Industry group";
  if (/^\d{5}$/.test(text)) return "NAICS industry";
  if (/^\d{6}$/.test(text)) return "National industry";
  return "Published level";
}

export function sourceFamilyLabel(value: string): string {
  switch (value) {
    case "bls_ppi":
      return "Prices · BLS PPI";
    case "bls_ces":
      return "Employment · BLS CES";
    case "fed_g17":
      return "Production & Capacity · Federal Reserve G.17";
    default:
      return value.replaceAll("_", " ");
  }
}

export function humanize(value: string): string {
  return value
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

export function changeDisplay(change: MomentumChange): string {
  if (change.value === null) return change.unavailable_reason ?? "Unavailable";
  const suffix = change.method === "percentage_point_change" ? " pp" : "%";
  const sign = change.value > 0 ? "+" : "";
  return `${sign}${change.value.toFixed(2)}${suffix}`;
}
