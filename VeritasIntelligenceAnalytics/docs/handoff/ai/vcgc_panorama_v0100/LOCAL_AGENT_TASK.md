以此 Windows 本機磁碟的工作副本為準，接手 VCGC 省 Token 工具強化與壓測。使用繁體中文。使用者已授權安裝必要的本機工具、可逆修復與工作分支提交。

先讀本機 CLAUDE.md、AGENTS.md 和既有每日教訓帳，載入當前任務 Top-2。執行原生 VCGC token、tools、handoff check。大型檔走 MDL158 read/slice/--if-etag；有效快取保留。全部正式業務動作走既有系統的入口。

先判讀套件中 VIA_TokenStress_v0100.py 的本機收據與失敗退出碼。基線至少 25 次獨立程序，候選採 25 對交錯量測、最多 3 個同時子程序。保留原始樣本、p50/p95、六項 gate 語義、鎖冊 SHA。304 命中只作條件讀取證據。測試保留 mtime/size 的內容改動、JSON depth 參數改動與檔案消失都必須失效。

套件的 CGC_MDL233_ToolActivate_v0110.py 原樣來自 GitHub PR #879，SHA-256 9ce1ffa570ffffd4f5e33d56fad3a1232791f7cdcc30a4b4263f653aec5df282。先核對本機是否已有相同或更新的官方修正。若尚未採用，先在隔離 Git worktree 測試，使用者本機工作內容保留；比較當前 main 與開放 PR 的最新版本及編號。重用已有修正，正式採用前完成 VCGC 自測、registry-sync 乾跑與所需登錄，保留舊版。套件不是已完成部署的證據。

Python 套件僅走現有 VCGC InstallGate。紀錄 sys.executable 與版本，清除本次子程序 PYTHONHOME 污染，確認 OMP/MKL/OPENBLAS/POLARS 執行緒限制。主機每槽的 numpy、cv2、FinMind 證據獨立核對；不在此輪重建環境。程序終止只處理本次啟動器有 PID 與身分記錄的孤兒。

市場資料及研報由本機引擎處理，交給模型的內容限程式碼結構、schema、計數、失敗座標與收據摘要。OmniRoute 只在允許的 AI 工具層，先驗連線。Graphify 僅 code-only 且局部查詢；工具未安裝或未實跑的狀態照實記錄。

VCGC 工具先完成，再逐系統處理 VDF、VRN 的既有需求。VDF 產出 Parquet 並唯讀回查，VRN 使用真實 PDF 在隔離 3.11 槽處理；驗收燈由各自所有者簽收。本輪原始目標是讓 VCGC 經常使用時省 Token 且有穩定可重複的壓測。最大三輪修復，以固定 scope 及環境的 red_after <= red_before 比對。成功後以既有備份流程保存並追加 lessons，工作分支留可審查提交，最後用三行說明實測結果、證據位置和仍需處理的項目。

逐層擴充為五層協作，第一層縮小任務與上下文，第二層共享內容指紋／ETag，第三層復用 AST／Graphify 依賴，第四層執行增量與 Parquet／DuckDB，第五層調配 Polars 運算與全機資源。先在同一真實工作上記錄各層耗時、命中率、CPU、RSS、溢寫量及端到端時間，成功才增加下一層。共用 fingerprint 要包含程式碼、規則、來源資料與必要環境版本；解析參數另外納入 AST 快取鍵。資料改動、規則改動或 ABI／套件變動沿依賴使快取失效；同一份指紋由入口計算後在本次可信工作內共享。多流程要共享全機預算，按作用中的道數分配 CPU／記憶體／DuckDB temp 配額，並從子程序讀回有效設定。避免加速器遞迴呼叫與各層重複冷啟動。各層的加速倍率僅供定位，簽核以端到端成果與等價輸出為準。
