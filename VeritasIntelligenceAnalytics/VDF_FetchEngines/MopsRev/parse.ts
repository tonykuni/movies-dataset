import logic from "./logic.json";

export type RevenueRow = {
  roc_year: number;
  month: number;
  market: string;
  origin: string;
  industry: string;
  ticker: string;
  name: string;
  group_id: string;
  rev_current: number | null;
  yoy_pct: number | null;
};

const ticker = new RegExp(logic.ticker);
const groups = logic.groups.map((group) => ({
  id: group.id,
  pattern: new RegExp(group.pattern),
}));

export function classify(code: string): string {
  const hit = groups.find((group) => group.pattern.test(code));
  return hit?.id ?? "UNMAPPED";
}

export function cleanNum(value: string): number | null {
  const text = value.replace(/,/g, "").replace(/&nbsp;/g, "").trim();
  if (!text || text === "-" || text === "不適用" || text === "N/A") return null;
  const n = Number(text);
  return Number.isFinite(n) ? n : null;
}

function cellsOf(row: string): string[] {
  return [...row.matchAll(/<td[^>]*>([\s\S]*?)<\/td>/gi)].map((match) =>
    match[1].replace(/<[^>]+>/g, "").replace(/&nbsp;/g, " ").replace(/\s+/g, " ").trim(),
  );
}

export function parseRevenuePage(html: string, rocYear: number, month: number, market: string, origin: string): RevenueRow[] {
  const rows: RevenueRow[] = [];
  const parts = html.split("產業別：");
  for (let i = 1; i < parts.length; i += 1) {
    const industry = (parts[i].split("<")[0] ?? "").trim() || "未分類";
    const lines = parts[i].match(/<tr[\s\S]*?<\/tr>/gi) ?? [];
    for (const line of lines) {
      const cells = cellsOf(line);
      const code = cells[logic.columns[0].index] ?? "";
      if (!ticker.test(code)) continue;
      const name = cells[logic.columns[1].index] ?? "";
      const rev = cleanNum(cells[logic.columns[2].index] ?? "");
      const yoy = cleanNum(cells[logic.columns[3].index] ?? "");
      rows.push({
        roc_year: rocYear,
        month,
        market,
        origin,
        industry,
        ticker: code,
        name,
        group_id: classify(code),
        rev_current: rev,
        yoy_pct: yoy,
      });
    }
  }
  return rows;
}

export function monthsOf(start: string, end: string): { year: number; month: number; roc: number }[] {
  const [sy, sm] = start.split("-").map(Number);
  const [ey, em] = end.split("-").map(Number);
  const out: { year: number; month: number; roc: number }[] = [];
  let year = sy;
  let month = sm;
  while (year < ey || (year === ey && month <= em)) {
    out.push({ year, month, roc: year - 1911 });
    month += 1;
    if (month === 13) {
      year += 1;
      month = 1;
    }
    if (out.length > logic.batch_cap_months) {
      throw new Error(`一批最多 ${logic.batch_cap_months} 個月`);
    }
  }
  if (out.length === 0) throw new Error("結束月份要比開始早");
  return out;
}

export { logic };
