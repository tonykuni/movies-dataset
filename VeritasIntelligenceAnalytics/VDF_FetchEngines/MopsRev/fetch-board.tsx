import { useState } from "react";
import { fetchRevenueBatch, type BatchResult } from "@/lib/fetch/batch.functions";
import type { Landed } from "@/lib/fetch/land";
import logic from "@/lib/fetch/logic.json";

export function FetchBoard() {
  const [start, setStart] = useState(logic.default_window.start);
  const [end, setEnd] = useState(logic.default_window.end);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [batch, setBatch] = useState<BatchResult | null>(null);
  const [landed, setLanded] = useState<Landed | null>(null);

  async function run() {
    setBusy(true);
    setError("");
    setBatch(null);
    setLanded(null);
    try {
      const result = await fetchRevenueBatch({ data: { start, end } });
      setBatch(result);
      if (result.rows.length === 0) {
        setError("這段沒有列。頁面可能還沒公告。");
        return;
      }
      const { land } = await import("@/lib/fetch/land");
      setLanded(await land(result.rows));
    } catch (err) {
      setError(err instanceof Error ? err.message : "這一批沒有跑完");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-8 px-4 py-6">
      <header className="flex flex-col gap-2">
        <p className="font-mono text-xs tracking-widest text-blue-ink">VDF · 月營收</p>
        <h1 className="text-3xl font-semibold tracking-tight">批次擷取</h1>
        <p className="text-sm leading-relaxed text-slate">
          頁面先寫進暫存，解析完就刪。留下的是 Parquet。下面那條 SQL 直接掃檔，不逐頁重抓。
        </p>
      </header>

      <section className="flex flex-col gap-3 border border-line bg-paper p-4">
        <div className="flex flex-col gap-2 sm:flex-row">
          <label className="flex flex-1 flex-col gap-1">
            <span className="text-xs text-slate">開始</span>
            <input
              value={start}
              onChange={(event) => setStart(event.target.value)}
              spellCheck={false}
              className="min-h-11 border border-line bg-paper px-3 font-mono text-sm outline-none focus:border-blue"
            />
          </label>
          <label className="flex flex-1 flex-col gap-1">
            <span className="text-xs text-slate">結束</span>
            <input
              value={end}
              onChange={(event) => setEnd(event.target.value)}
              spellCheck={false}
              className="min-h-11 border border-line bg-paper px-3 font-mono text-sm outline-none focus:border-blue"
            />
          </label>
          <button
            type="button"
            onClick={run}
            disabled={busy}
            className="min-h-11 bg-ink px-4 text-sm font-medium text-paper disabled:opacity-60 sm:self-end"
          >
            {busy ? "擷取中" : "跑一批"}
          </button>
        </div>
        <p className="text-xs text-slate">一批最多 {logic.batch_cap_months} 個月。金額單位是新台幣仟元。</p>
        {error ? <p className="text-sm text-terra-ink">{error}</p> : null}
        {batch ? (
          <p className="font-mono text-xs text-slate">
            {batch.rows.length.toLocaleString("zh-Hant")} 列 · {batch.pages} 頁 · 暫存 {batch.tempFiles}{" "}
            {batch.tempDeleted ? "已刪" : "還在"} · 抓取 {batch.fetchMs} ms
            {landed ? ` · 掃檔 ${landed.queryMs} ms` : ""}
          </p>
        ) : null}
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-semibold">最快捷取</h2>
        <code className="block overflow-auto bg-ink p-3 font-mono text-xs text-paper">{logic.fast_sql}</code>
        {landed && landed.rows.length > 0 ? (
          <table className="w-full border-collapse border border-line text-sm">
            <thead>
              <tr className="text-left text-xs text-slate">
                <th className="border-b border-line px-3 py-2 font-medium">市場</th>
                <th className="border-b border-line px-3 py-2 font-medium">月份</th>
                <th className="border-b border-line px-3 py-2 text-right font-medium">家數</th>
                <th className="border-b border-line px-3 py-2 text-right font-medium">營收仟元</th>
              </tr>
            </thead>
            <tbody>
              {landed.rows.map((row) => (
                <tr key={`${row.market}-${row.ym}`}>
                  <td className="border-b border-line px-3 py-2">{row.market}</td>
                  <td className="border-b border-line px-3 py-2 font-mono">{row.ym}</td>
                  <td className="border-b border-line px-3 py-2 text-right font-mono">{row.names.toLocaleString("zh-Hant")}</td>
                  <td className="border-b border-line px-3 py-2 text-right font-mono">{row.rev_k.toLocaleString("zh-Hant")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p className="text-sm text-slate">還沒跑。跑完之後，這張表來自 Parquet，不是網頁。</p>
        )}
        {batch && batch.misses.length > 0 ? (
          <p className="text-xs text-amber-ink">缺頁：{batch.misses.join("、")}</p>
        ) : null}
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-semibold">分群與起始日</h2>
        <ul className="flex flex-col border border-line">
          {logic.groups.map((group) => (
            <li key={group.id} className="flex items-baseline justify-between gap-3 border-b border-line px-3 py-3 last:border-b-0">
              <span className="text-sm">{group.zh}</span>
              <span className="font-mono text-xs text-slate">
                {group.start} · {group.grain}
              </span>
            </li>
          ))}
        </ul>
      </section>

      <section className="flex flex-col gap-2">
        <h2 className="text-lg font-semibold">同義字</h2>
        <ul className="flex flex-col gap-2">
          {logic.columns
            .filter((column) => column.aliases.length > 0)
            .map((column) => (
              <li key={column.canonical} className="font-mono text-xs text-slate">
                {column.aliases.join(" / ")} → {column.canonical}
              </li>
            ))}
        </ul>
      </section>
    </main>
  );
}
