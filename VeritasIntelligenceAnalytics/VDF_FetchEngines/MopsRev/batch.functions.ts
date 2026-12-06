import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { createServerFn } from "@tanstack/react-start";
import { logic, monthsOf, parseRevenuePage, type RevenueRow } from "./parse";

export type BatchResult = {
  rows: RevenueRow[];
  pages: number;
  tempFiles: number;
  tempDeleted: boolean;
  misses: string[];
  fetchMs: number;
};

async function pull(url: string, file: string): Promise<string | null> {
  const response = await fetch(url, {
    headers: { "user-agent": "Mozilla/5.0" },
    signal: AbortSignal.timeout(25000),
  });
  if (!response.ok) return null;
  const bytes = new Uint8Array(await response.arrayBuffer());
  await writeFile(file, bytes);
  const raw = await readFile(file);
  return new TextDecoder("big5").decode(raw);
}

export const fetchRevenueBatch = createServerFn({ method: "POST" })
  .validator((input: unknown) => {
    const value = input as { start?: string; end?: string };
    if (!value?.start || !/^\d{4}-\d{2}$/.test(value.start)) throw new Error("起始要 YYYY-MM");
    if (!value?.end || !/^\d{4}-\d{2}$/.test(value.end)) throw new Error("結束要 YYYY-MM");
    monthsOf(value.start, value.end);
    return { start: value.start, end: value.end };
  })
  .handler(async ({ data }): Promise<BatchResult> => {
    const started = Date.now();
    const months = monthsOf(data.start, data.end);
    const jobs = months.flatMap((item) =>
      logic.lanes.map((lane) => ({
        ...item,
        ...lane,
        url: logic.url
          .replace("{lane}", lane.lane)
          .replace("{roc}", String(item.roc))
          .replace("{month}", String(item.month))
          .replace("{kind}", String(lane.kind)),
      })),
    );
    const dir = await mkdtemp(path.join(tmpdir(), logic.temp.prefix));
    const rows: RevenueRow[] = [];
    const misses: string[] = [];
    let tempFiles = 0;
    try {
      let cursor = 0;
      async function worker() {
        while (cursor < jobs.length) {
          const job = jobs[cursor];
          cursor += 1;
          const file = path.join(dir, `${job.market}_${job.origin}_${job.year}_${job.month}.html`);
          try {
            const html = await pull(job.url, file);
            tempFiles += 1;
            if (!html) {
              misses.push(`${job.year}-${String(job.month).padStart(2, "0")} ${job.market} ${job.origin}`);
              continue;
            }
            rows.push(...parseRevenuePage(html, job.roc, job.month, job.market, job.origin));
          } catch {
            misses.push(`${job.year}-${String(job.month).padStart(2, "0")} ${job.market} ${job.origin}`);
          }
        }
      }
      await Promise.all(Array.from({ length: 4 }, () => worker()));
    } finally {
      await rm(dir, { recursive: true, force: true });
    }
    return {
      rows,
      pages: jobs.length,
      tempFiles,
      tempDeleted: logic.temp.delete_after_parse,
      misses,
      fetchMs: Date.now() - started,
    };
  });
