# VIA 備份卡(多 AI 共讀 · 只讀這一張就好)· 2026-11-29T18:41:21Z

- 最新備份:20261129_174509Z · 753 檔 · git claude/sweet-hamilton-gei01h@90af5db78e21
- 各系統檔數:GRAPHIFY 1 · GRAPHIFY_VCGC 0 · HANDOFF 599 · OMNIROUTE 3 · VAP 6 · VCGC 62 · VDF 20 · VQG 3 · VRN2 59
- 最近 check:**YELLOW** · 2026-11-29T18:41:21Z · 可開工 · 但:23 檔變了 / git 已前進 90af5db7→8dfd60c9 / 另:1 個系統 0 檔 · 11 個範圍樣式沒對到檔
- 最近還原:**GRAY** · — · —
- Graphify:AOS 有圖 2026-11-29T18:05Z · VCGC 有圖 2026-11-29T18:40Z · VDF 有圖 2026-11-29T18:40Z · VQG 有圖 2026-11-29T18:05Z · VRN 有圖 2026-11-29T18:06Z · VRN_Shared 有圖 2026-11-29T18:05Z

指令(一行一個):
- `via-bak(備份 + Graphify / OmniRoute)`
- `via-bak check(對倉)`
- `via-bak restore(乾跑:先驗證再列計畫)`
- `via-bak restore --apply [--sys VCGC] [--only <路徑片段>](先另存現檔再還原)`
- `via-bak card(重寫本卡)`
- `via-graph status · via-graph query "<問題>" --sys VRN`

規則:本卡只有計數 · 路徑 · sha 前 12 碼,沒有資料內容;備份夾只增;還原預設乾跑。
