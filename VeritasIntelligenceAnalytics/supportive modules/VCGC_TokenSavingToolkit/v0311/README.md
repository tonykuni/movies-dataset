# PanoramaFusion v0311

整合 v0310 治理保護與 20 類指令故障防護。所有程式邏輯在單一 Python 引擎；PowerShell 只設定編碼並啟動。前版與其他系統維持原樣。

| 入口 | 作用 |
|---|---|
| `1` / `unify` | 建立模組整併、完整 def 修復、FNC-LIB 與綁定候選 |
| `2` / `sweep` | 正反正三輪盤點、同輪候選及最後全查；不得退役 |
| `both` | 共用一次盤點與候選；不重複各跑一次 |
| `risks` | 原有治理風險與新增 F01–F20 故障目錄 |
| `test --selftest` | 四套完整隔離測試；輸出 JSON 摘要 |

```powershell
python -X utf8 .\VIA_PanoramaFusion_SuperEngine_v0311.py test --selftest
python -X utf8 .\VIA_PanoramaFusion_SuperEngine_v0311.py both --config "既有設定檔完整路徑" --check-only
python -X utf8 .\VIA_PanoramaFusion_SuperEngine_v0311.py 1 --config "既有設定檔完整路徑" --request-id "tony-review-001"
```

設定未就緒時先用 `init --root` 建立，再依現有 VCGC adapter 規格接入。`--root`、`--work`、`--config` 可置於三指令前後。工作目錄必須在專案 root 外。所有參數集中在引擎頂部；舊設定不覆寫，必要時產生 effective-config snapshot 供子程序一致使用。

`--apply` 沿用 v0310 保護：只產候選並顯示 `apply_refused`，不寫回原始程式、不自行刪除舊檔。環境缺項交由既有環境管理器；不自行安裝。外部模型只允許結構／schema，原碼深修保持停用。其他系統與無法確認 owner 的檔案只盤點。

`--request-id` 用於去重；同 ID 且控制／來源未變時重用結果。改操作或來源即拒絕；未完成請求回 `RECOVERY_REQUIRED`。遇 `BUSY` 等既有作業結束，不刪未知程序。外部提交逾時只查 owner 狀態，不自動重送。

164 項測試包含 107 底層核心／流程回歸、40 故障注入與 17 公開指令／治理保護。核心測試明確選用內部交易函式且僅操作暫存 fixture；公開三指令無原地寫入權。測試使用 Linux、本機 mock 路由及假工具，未代表 Windows PC、真實模型、正式 Graphify／OmniRoute／agent-mem、正式加速速度或原生發號通過。

正式鎖冊接線為加速器 v1141、網路工具 v1652；保留 SHA 驗證、ETag、AST 骨架與切片。工具組發布不等於實機自動啟用。OneDrive 雲端接收與 PC 下載／執行收據分開判讀。

詳見 `VIA_Failure20_Matrix_v0311.md`、HTML 矩陣、CSV 測試方法證據、QA 收據與 release manifest。
