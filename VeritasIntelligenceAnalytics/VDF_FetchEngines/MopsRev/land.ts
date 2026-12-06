import * as duckdb from "@duckdb/duckdb-wasm";
import ehWasm from "@duckdb/duckdb-wasm/dist/duckdb-eh.wasm?url";
import mvpWasm from "@duckdb/duckdb-wasm/dist/duckdb-mvp.wasm?url";
import ehWorker from "@duckdb/duckdb-wasm/dist/duckdb-browser-eh.worker.js?url";
import mvpWorker from "@duckdb/duckdb-wasm/dist/duckdb-browser-mvp.worker.js?url";
import logic from "./logic.json";
import type { RevenueRow } from "./parse";

export type FastRow = {
  market: string;
  ym: string;
  names: number;
  rev_k: number;
};

export type Landed = {
  queryMs: number;
  tempDropped: boolean;
  parquet: string;
  rows: FastRow[];
};

let dbPromise: Promise<duckdb.AsyncDuckDB> | null = null;

function openDb() {
  if (!dbPromise) {
    dbPromise = (async () => {
      const bundle = await duckdb.selectBundle({
        mvp: { mainModule: mvpWasm, mainWorker: mvpWorker },
        eh: { mainModule: ehWasm, mainWorker: ehWorker },
      });
      const worker = new Worker(bundle.mainWorker!);
      const db = new duckdb.AsyncDuckDB(new duckdb.ConsoleLogger(), worker);
      await db.instantiate(bundle.mainModule);
      return db;
    })();
  }
  return dbPromise;
}

function plain(value: unknown): string | number {
  if (typeof value === "bigint") return Number(value);
  if (typeof value === "number") return value;
  return String(value ?? "");
}

export async function land(rows: RevenueRow[]): Promise<Landed> {
  const db = await openDb();
  const conn = await db.connect();
  try {
    await conn.query("PRAGMA enable_object_cache");
    await conn.query("SET preserve_insertion_order = false");
    await db.registerFileText("vdf_temp/batch.json", JSON.stringify(rows));
    await conn.query(`
      COPY (
        SELECT market::VARCHAR AS market,
               roc_year::SMALLINT AS roc_year,
               month::UTINYINT AS month,
               rev_current::DOUBLE AS rev_current
        FROM read_json(
          'vdf_temp/batch.json',
          columns = {market: 'VARCHAR', roc_year: 'SMALLINT', month: 'UTINYINT', rev_current: 'DOUBLE'}
        )
        ORDER BY roc_year, month, market
      ) TO 'store/rev.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)
    `);
    await db.dropFile("vdf_temp/batch.json");
    const started = performance.now();
    const table = await conn.query(logic.fast_sql);
    const queryMs = Math.round(performance.now() - started);
    const out: FastRow[] = table.toArray().map((row) => ({
      market: String(plain(row.market)),
      ym: String(plain(row.ym)),
      names: Number(plain(row.names)),
      rev_k: Number(plain(row.rev_k)),
    }));
    return { queryMs, tempDropped: true, parquet: "store/rev.parquet", rows: out };
  } finally {
    await conn.close();
  }
}
