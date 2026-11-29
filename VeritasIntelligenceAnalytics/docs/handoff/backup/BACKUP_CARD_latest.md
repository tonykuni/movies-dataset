# VIA 備份卡(多 AI 共讀 · 只讀這一張就好)· 2026-11-29T02:27:19Z

- 最新備份:20261124_083253Z · 622 檔 · git claude/optimistic-goodall-yhalc5@c0054ccd293c
- 各系統檔數:GRAPHIFY 2 · HANDOFF 450 · OMNIROUTE 3 · VAP 6 · VCGC 62 · VDF 18 · VQG 3 · VRN2 59
- 最近 check:**YELLOW** · 2026-11-29T02:27:19Z · 可開工 · 但:267 檔變了 / git 已前進 c0054ccd→0f31cc73 / 另:0 個系統 0 檔 · 6 個範圍樣式沒對到檔
- 最近還原:**GRAY** · — · —
- Graphify:VCGC 有圖 2026-11-29T02:12Z · VDF 有圖 2026-11-29T02:09Z

指令(一行一個):
- `via-bak(備份 + Graphify / OmniRoute)`
- `via-bak check(對倉)`
- `via-bak restore(乾跑:先驗證再列計畫)`
- `via-bak restore --apply [--sys VCGC] [--only <路徑片段>](先另存現檔再還原)`
- `via-bak card(重寫本卡)`
- `via-graph status · via-graph query "<問題>" --sys VRN`

規則:本卡只有計數 · 路徑 · sha 前 12 碼,沒有資料內容;備份夾只增;還原預設乾跑。
