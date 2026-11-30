VERITAS INTELLIGENCE ANALYTICS
牘｜Veritas ReportNova
三道啟動、資源監控與有界最佳化測試交付。


這是獨立候選交付包，未取代現行 VRN 入口、未修改 VCGC／VDF 正本與中央號冊。程式與已測封存包相同；公開版只保留程式、參數、schema、測試與資源證據，移除原始研報／擷取內容，公開報告中的樣本名稱及執行器路徑已匿名化。

解壓 source ZIP 至新的測試資料夾，在含 Run_VRN.py 的目錄，以既有 VRN Python 環境執行：

```powershell
python .\Run_VRN.py --samples "C:\測試樣本報告"
```

普通啟動處理全部 PDF／DOCX 與全部頁；加 --tune 只比較前三份檔案、每 PDF 前兩頁，最多三輪。啟動與判斷均為 Python，三道獨立 PID，0.1 秒採樣 CPU／RSS／I/O、五秒心跳、資源預算限流，保存相同版本／依賴／輸入範圍／硬體的建議。沒有安裝常駐服務或工作排程。

原始 PDF 實跑：三份各兩頁，32.91→24.97 秒，確認輪 24.33 秒；三輪 82.54 秒。最終可驗收輸出雜湊一致，7 個 REVIEW 區塊仍未通過。兩次可攜啟動另用原始 PDF 全 4 頁，第二次成功重用建議且重新擷取。

87 個不同 unittest 各跑三輪，261 次通過；上傳前同一份程式另重跑 87 項及登記稽核通過。指定 pytest 缺件，治理仍 BLOCKED。Windows、真實 Word、Heavy 模型、實際三系統管理器及資料庫部署仍待驗。服務／遠端只探測狀態，不代按同意。

現役命名層 7 MDL／16 ENV，單檔最大 465 行；24 個相容轉發器及 30 個凍結參考另列。內部候選編號不冒充中央正式核號。v1141／v1652 原件保留，執行合規衍生橋，未宣稱全部 20 項加速器已啟用。

Startup_Resources.csv 前三列是品牌表頭，程式讀取用 skiprows=3。CPU 是含已等待子程序的累計秒數；RSS 是 0.1 秒程序樹取樣和，可能重複共享頁，非 OS 絕對峰值。來源指紋與效能摘要見 Startup_Summary.json，測試摘要見 Evidence。

此包只在交付區，未接管正式入口；合併前仍需完成主機驗收及 Codex 審查。

公開程式包：[下載 source ZIP](VRN_StartupMonitor_20261130_v0104_source.zip) · [監控報告](VRN_Startup_Monitor.html) · [資源 CSV](Startup_Resources.csv)

公開包 SHA-256：`77a120c0a4a1bdae07529ef78c7713dca3c683ef18c9829473b03a10e0c3c28e`。來源封存包 SHA-256：`cd6042fb91d21e0e25a966d401c5f865a7112c7549067e3aba51dba6c37f2cb8`。兩包不同：程式位元相同，公開包已排除研報內容與擷取輸出。

這是交付區候選；正式系統尚未接管，不自行合併 PR。請等 Codex 審查及主機驗收完成後再評估合併。
