export function formatNumber(value: unknown, digits = 2): string {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    return "—";
  }
  return value.toLocaleString(undefined, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function formatPercent(value: unknown): string {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    return "—";
  }
  return `${formatNumber(value, 1)}%`;
}

export function formatCell(value: unknown, column: string): string {
  if (column === "year" && typeof value === "number" && Number.isInteger(value)) {
    return String(value);
  }
  if (typeof value === "number") return formatNumber(value);
  if (value === null || value === undefined || value === "") return "—";
  return String(value);
}
