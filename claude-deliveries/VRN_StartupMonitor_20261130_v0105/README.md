VERITAS INTELLIGENCE ANALYTICS
牘｜Veritas ReportNova
三道啟動、資源監控與有界最佳化測試交付 · v0105(取代 v0104,修 PR #814 Codex 兩項)

這是獨立候選交付包,未取代現行 VRN 入口、未修改 VCGC／VDF 正本與中央號冊。v0104(PR #814)一字不動;本版在它的程式上只改兩支模組。

## 本版改了什麼

- **P1 鎖定樣式**:啟動監控報告(`render_startup()`)與治理頁(`render()`)的樣式改由 `locked_css()` 生成,只用 `VIA_UI_Template_SSOT` 的鎖定 token(在倉內取尾版;單獨解壓時用包內 `authority_snapshot/VIA_UI_Template_SSOT_v0104.json`,位元相同)。本資料夾的兩頁與圖表也改用同一份 token:內容不變,只換樣式與圖表配色(對照表在 `Delivery_Manifest.json`)。
- **P2 大檔不被固定預算砍掉**:普通啟動在原預算 `max(lane_timeout_seconds, documents_count × seconds_per_document)` 內行為不變;超過預算後,只有整棵程序樹的 CPU 與 I/O 停住超過 `lane_timeout_seconds` 才停那一道;進度基準只在認定有進度時前移,很慢的 CPU 增量也會累積。沒有新增參數(共享契約不開放改值)。

## 怎麼跑

解壓 source ZIP 至新的測試資料夾,在含 Run_VRN.py 的目錄,以既有 VRN Python 環境執行:

```powershell
python .\Run_VRN.py --samples "C:\測試樣本報告"
```

## 驗證(容器)

- startup_tests 28 項 × 3 全過(原 15 + 新 13:鎖定樣式 5 · 停道規則 8)。
- 治理頁實渲染:`<style>` 等於 `locked_css()`,token 定義之外沒有色碼或 Arial。
- 執行期註冊冊:用包內 `describe()` 重建改過的兩列,既有函式號全留,新增 FNC024–027;`audit()` PASS(77/77 · 0 issue)。
- `SHA256SUMS.json` 222 檔全對。

## 還沒驗的

- governance 16 · manager 45 · recovery 11 項需要 pymupdf,要在主機的 VRN 環境跑。
- 效能數字仍是 v0104 那一輪的實測(最長一道 21.8 秒,沒碰到新停道規則)。
- 7 個 REVIEW 區塊照舊;Windows、正式三系統管理器未驗。
- 包內 MDL001–007 是包內標籤,跟現役模組號撞號;接成正式入口前要由 VRN 自己重新編號。

公開程式包:[下載 source ZIP](VRN_StartupMonitor_20261130_v0105_source.zip) · [監控報告](VRN_Startup_Monitor.html) · [治理頁](VRN_Governance_Matrix.html) · [資源 CSV](Startup_Resources.csv)
