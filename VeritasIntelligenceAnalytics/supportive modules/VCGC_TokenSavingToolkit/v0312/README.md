# VIA PanoramaFusion v0312 · 單檔 Python／HTML 工作台

下載主程式一個 Python 檔即可啟動：

```powershell
python -X utf8 .\VIA_PanoramaFusion_SuperEngine_v0312.py
```

程式自動開啟預設瀏覽器，只監聽 127.0.0.1。可選檔案夾、單檔、manifest 系統或自訂系統，提供三指令、進度、四區矩陣、篩選、取消、HTML／JSON 下載、19 個指令範本與 6 組 Prompt。閒置不重掃；按開始／更新才檢查。無法開瀏覽器時，終端顯示本機 URL；無 Tk 選檔視窗時可直接貼路徑。

執行範圍：

| 功能 | 實際狀態 |
|---|---|
| 1 / 模組化候選 | 依 owner／依賴限制，建立 AST 修復候選與 FNC 目錄候選 |
| 2 / Step 1/2 | 唯讀 A、獨立鮮讀 B、第三輪鮮讀與最後 SHA 核對 |
| both | 共用基準、候選、靜態棘輪及最後核對 |
| 指令／Prompt | 7 模組、19 範本、6 Prompt、32 能力與 13 外部支援目錄；只供複製 |
| 正式工具 | 以本機鎖冊與 SHA 載入 v1141；缺少時顯示 bounded stdlib fallback |
| PC／服務 | Windows 原生選檔、瀏覽器視覺、正式 Graphify／模型／記憶與原生驗收待證據 |

本機 UI 不匯入或執行目標程式，不覆寫來源、不刪舊版、不改官方註冊、不安裝套件、不啟動遠端服務、不做 Git 還原／提交。只能對確認 VCGC owner 的低風險 Python 建立隔離候選；註解／錨點、高耦合、依賴循環、他系統及未知 owner 都保留給 owner。候選編譯與靜態紅燈棘輪不是行為或整合測試通過。

工作輸出預設位於 LOCALAPPDATA（Windows）／暫存根目錄下的 VIA/PanoramaFusion/desktop_v0312，必須在目標範圍外。若選取的範圍涵蓋輸出根目錄，系統拒絕，避免自掃與覆寫。最多 2 workers、5000 個檔案、2000 個 Python、2 MiB 單一 Python、128 MiB Python 合計；超限列明阻擋，不假稱完整掃過。參數集中於主程式頂部。

只有受 token／Origin／Host 驗證的本機 HTTP API 可觸發掃描；網頁只提供開始、取消、選路徑、產範本與下載，沒有任意 shell 執行介面。目標輸入、Prompt 與檔名皆當資料處理。

222 項 Python 隔離測試通過（164 核心／流程／治理＋58 桌面與範本）；14 項 Node VM DOM＋真實 loopback HTTP 檢查通過。此環境的 Chromium binary 不完整，瀏覽器排版與 Windows 原生視窗未實測。單檔啟動、預設瀏覽器呼叫及選檔佇列已測；GUI 實機驗收仍待 PC。

主程式不需要旁邊的測試或文件。完整包另含測試、範本、能力表與證據；`test --selftest` 要與五份測試檔放在一起。既有 CLI 保留原契約；本文的新 UI／Prompt 入口不會執行那些原生動作。
