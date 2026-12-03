# VIA 備份卡(多 AI 共讀 · 只讀這一張就好)· 2026-12-03T19:00:28Z

- 最新備份:20261201_124403Z · 806 檔 · git main@00e0fa25048a
- 各系統檔數:GRAPHIFY 9 · GRAPHIFY_VCGC 25 · HANDOFF 645 · OMNIROUTE 3 · VAP 6 · VCGC 62 · VDF 20 · VQG 3 · VRN2 59
- 最近 check:**YELLOW** · 2026-12-03T19:00:28Z · 可開工 · 但:575 檔變了 / 7 檔缺 / zip NOT_LOCAL / git 已前進 00e0fa25→d7ed5fa7 / 另:0 個系統 0 檔 · 3 個範圍樣式沒對到檔
- 最近還原:**GRAY** · — · —
- Graphify:AOS 有圖 2026-12-01T00:38Z · VCGC 有圖 2026-12-03T18:59Z · VDF 有圖 2026-12-03T18:59Z · VQG 有圖 2026-12-01T00:38Z · VRN 有圖 2026-12-03T19:00Z · VRN_Shared 有圖 2026-12-01T00:38Z

指令(一行一個):
- `via-bak(備份 + Graphify / OmniRoute)`
- `via-bak check(對倉)`
- `via-bak restore(乾跑:先驗證再列計畫)`
- `via-bak restore --apply [--sys VCGC] [--only <路徑片段>](先另存現檔再還原)`
- `via-bak card(重寫本卡)`
- `via-graph status · via-graph query "<問題>" --sys VRN`

規則:本卡只有計數 · 路徑 · sha 前 12 碼,沒有資料內容;備份夾只增;還原預設乾跑。
