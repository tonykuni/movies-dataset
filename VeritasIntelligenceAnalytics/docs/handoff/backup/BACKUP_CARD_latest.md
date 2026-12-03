# VIA 備份卡(多 AI 共讀 · 只讀這一張就好)· 2026-12-03T00:10:01Z

- 最新備份:20261203_000945Z · 832 檔 · git main@00e0fa25048a
- 各系統檔數:GRAPHIFY 9 · GRAPHIFY_VCGC 25 · HANDOFF 645 · OMNIROUTE 3 · VAP 6 · VCGC 62 · VDF 20 · VQG 3 · VRN2 59
- 最近 check:**YELLOW** · 2026-12-03T00:10:00Z · 可開工 · 但:3 個範圍樣式沒對到檔(HANDOFF 2·VCGC 1)
- 最近還原:**GRAY** · — · —
- Graphify:VCGC 沒圖 · VDF 有圖 2026-11-06T09:24Z · VRN 有圖 2026-11-06T09:09Z · VRN_Shared 有圖 2026-11-06T09:19Z · AOS 有圖 2026-11-25T08:41Z · VCG 沒圖 · VCGC 有圖 2026-11-30T03:23Z · VDF 有圖 2026-11-30T03:26Z · VQG 有圖 2026-11-25T08:41Z · VRN 有圖 2026-11-25T17:00Z · VRN_Shared 有圖 2026-11-25T08:40Z

指令(一行一個):
- `via-bak(備份 + Graphify / OmniRoute)`
- `via-bak check(對倉)`
- `via-bak restore(乾跑:先驗證再列計畫)`
- `via-bak restore --apply [--sys VCGC] [--only <路徑片段>](先另存現檔再還原)`
- `via-bak card(重寫本卡)`
- `via-graph status · via-graph query "<問題>" --sys VRN`

規則:本卡只有計數 · 路徑 · sha 前 12 碼,沒有資料內容;備份夾只增;還原預設乾跑。
