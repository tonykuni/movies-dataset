# VQG 第一部分 指標定義與 VDF 原始資料需求

## def 01 系統分工

本交付屬於VQG。VQG定義指標、計算政策、原始輸入需求與驗收；VDF依需求擷取來源並輸出Parquet，DuckDB管理與查詢；VAP接收VQG結果顯示。VDF不是本交付的系統身分。

此目錄是未接入現役入口的規格候選：沒有改VQG_AllInOne、VDF管理器、凍結引擎、中央SSOT、啟動器或既有UI。INPUT號僅是清單列號，未冒稱中央SSOT已發號；正式註冊與實機接線仍待各系統管理器完成。

## def 02 原始擷取清單

沿用25項舊需求的legacy_request_id，再補7項。舊收據日期只作來源線索，不在這次重新宣告行情覆蓋通過。P0先處理核心價量／ETF／必要風險輸入，P1接籌碼、基本面、族群與全球比較，P2延後擴充。

| 清單列號 | 舊ID | 優先 | VDF要抓什麼 | 候選來源 |
|---|---|---|---|---|
| INPUT-001 | VDF-001 | P0 | 上市櫃公司與證券主檔 | TWSE／TPEx／官方 ISIN |
| INPUT-002 | VDF-002 | P0 | 市場交易日與時段 | TWSE／TPEx／各國交易所 |
| INPUT-003 | VDF-003 | P0 | 個股原始 OHLC 與總量值 | TWSE／TPEx |
| INPUT-004 | VDF-004 | P0 | 個股還原價與來源調整因子 | VDF既存StockData／yfinance |
| INPUT-005 | VDF-005 | P0 | 當沖逐股明細與市場統計 | TWSE／TPEx |
| INPUT-006 | VDF-006 | P0 | 加權與櫃買指數價量 | TWSE／TPEx |
| INPUT-007 | VDF-007 | P0 | 三大法人逐股與市場買賣 | TWSE／TPEx |
| INPUT-008 | VDF-008 | P0 | 融資融券餘額與增減原始欄位 | TWSE／TPEx |
| INPUT-009 | VDF-009 | P1 | 借券與賣出相關原始資料 | TWSE／TPEx |
| INPUT-010 | VDF-010 | P0 | 股數變動與價格調整事件 | TWSE／TPEx／MOPS／公司公告 |
| INPUT-011 | VDF-011 | P1 | 發行股數與流通股資料 | MOPS／TWSE／TPEx／有授權來源 |
| INPUT-012 | VDF-012 | P1 | 個股月營收原值與公告 | MOPS |
| INPUT-013 | VDF-013 | P1 | 稀釋EPS、BVPS與財報原值 | MOPS／公司財報 |
| INPUT-014 | VDF-014 | P1 | 現金股利宣告與實際發放 | MOPS／TWSE／TPEx／公司或投信公告 |
| INPUT-015 | VDF-015 | P1 | FactSet目標價與未來年度預估 | FactSet授權資料／可追溯公開轉載 |
| INPUT-016 | VDF-016 | P1 | Yahoo目標價、評等與分析師數 | Yahoo Finance／yfinance |
| INPUT-017 | VDF-017 | P1 | 各體系兩階層分類目錄 | TWSE／TPEx／Yahoo／S&P與Dow Jones來源 |
| INPUT-018 | VDF-018 | P1 | 故事族群原始名單與產品證據 | 既有名冊／財報狗／永豐／公司官方資料 |
| INPUT-019 | VDF-019 | P0 | 主動式台股ETF母體與上市狀態 | TWSE／TPEx／官方ISIN／投信 |
| INPUT-020 | VDF-020 | P0 | 每日完整ETF實際持股快照 | 各投信官方每日持股 |
| INPUT-021 | VDF-021 | P0 | 每日NAV、AUM與受益單位 | 投信／TWSE／TPEx／SITCA |
| INPUT-022 | VDF-022 | P1 | 經理人任期、費率與基金風格 | 投信官方／公開說明書／SITCA |
| INPUT-023 | VDF-023 | P1 | 全球指數、匯率、原油與價格 | 官方市場／Yahoo／FRED等既有VDF來源 |
| INPUT-024 | VDF-024 | P1 | MSCI／FactSet等來源公布的估值 | TWSE／TPEx／MSCI／FactSet |
| INPUT-025 | VDF-025 | P1 | 事件新聞與時間證據 | 至少兩家獨立主流媒體／官方公告 |
| INPUT-026 | 新增 | P1 | 指數成分、權重與科技業分類 | 指數供應商／交易所／有授權分類來源 |
| INPUT-027 | 新增 | P1 | 跨國融資、信用額度與市場規模 | 各國交易所／監理機關／證金公司 |
| INPUT-028 | 新增 | P2 | 期貨未平倉與合約規格 | TAIFEX／各衍生品交易所 |
| INPUT-029 | 新增 | P0 | 無風險利率、殖利率與固定收益原值 | 央行／財政部／官方統計及既有VDF來源 |
| INPUT-030 | 新增 | P1 | 官方VIX／台指VIX | Cboe／TAIFEX |
| INPUT-031 | 新增 | P0 | 交易資格、漲跌停及成本規則 | 交易所／監理機關／券商明示費率 |
| INPUT-032 | 新增 | P0 | 來源文件、批次與修訂證據 | 所有來源的公告／API／PDF或網頁原件 |

## def 03 擷取的原始欄位

逐項欄位、主鍵、歷史範圍、頻率、修訂規則、單位、輸出檔名與待驗事項見VQG_VDF_Raw_Input_Requests_v0101.parquet。VQG_Raw_Field_Requirements_v0101.parquet逐列列出原始欄位，型別尚須與真實來源schema對照，不能當作已完成資料表。

量值至少保存原始OHLC、總股數、總成交值、當沖原始股數、當沖買進值、當沖賣出值、股／張及單雙邊定義。價格研究使用同一還原基礎；只有Adj Close時不能把其他raw OHLC直接標為Adj。來源有還原價／因子則VDF保留；缺值時由VQG按核准政策轉換並驗算。

共同欄位：source_id、source_url、observation_date、source_asof、published_at、retrieved_at、available_at、availability_basis、revision_id、revision_seq、batch_id、source_sha256、source_unit、currency、session_scope、quality_status、missing_reason、schema_version。原始公布時間未知不猜測，用首次觀測作保守可用時點並標明依據。

## def 04 VQG負責的衍生欄位

| 衍生輸出 | VDF原始依賴 | 負責者 |
|---|---|---|
| 扣當沖成交量Vn | 總股數、來源當沖股數與口徑 | VQG |
| 扣當沖成交值等值An | 總值、當沖買進與賣出值 | VQG |
| 去2330大盤分母／族群占比 | 同口徑全市場、2330明細與當時族群名單 | VQG |
| RSI／MACD／KD等技術指標 | 還原OHLC、交易日、Vn／An（需要量值者） | VQG |
| Leader／Peer／Lagger／Irrelevant | 當時群組、產品證據、去大盤報酬與有效樣本 | VQG |
| 大中小型股與族群價格指數 | 發行／流通股、來源市值、成分有效日、價格 | VQG |
| ETF申贖調整與持股變化代理 | 完整日終持股、NAV/AUM、受益單位、股本事件 | VQG |
| YOY／MoM、Forward PE／PBR帶 | 月營收、公告與財報、共識快照及股價基礎 | VQG |
| 滾動Benchmark、績效、回撤與混合指標 | 已驗證輸入、VQG淨值及當時可得參數 | VQG |

An=Araw−(當沖買進值+賣出值)/2是本版研究用參與等值proxy，不是逐筆精確非當沖交易額，也不是資金淨流入。資料缺漏或口徑未驗證即null，不靜默補0、不重扣。法人股數×收盤價只能另標估值代理，不當作官方成交金額。

同股可在不同族群各完整計入一次；整體跨群總計取security_id聯集去重。ex2330占比分子、分母須同母體都排除2330。ETF實際持股、PCF、預估清單不可混接；權重變化不等於真實管理人意圖。

## def 05 Parquet與DuckDB介接

資料正式輸出只用Parquet；不新增CSV或SQLite主庫。raw層由VDF寫入，vqg層由VQG計算，published層供VAP讀取。DuckDB以read_parquet建立查詢與版本視圖，業務Parquet仍是資料檔正本。

先查既有有效分片與watermark，再補缺日／新版本；同日來源修訂保留新版本及證據後原子切換，不蓋掉舊PIT證據。current查詢不等於PIT：回測必須先過濾available_at≤決策時點，再按商業鍵選當時最新revision。不同來源不因數值相同就合併。

本包DuckDB SQL只管理需求與指標的metadata，不含行情，也沒有連到使用者本機資料庫；執行時工作目錄須是本目錄。VDF實際資料夾與現役表頭由管理器盤點後才配置，不在新程式硬寫個人Windows路徑。

## def 06 時間範圍與來源限制

台股個股目標2022起；若先使用2023起資料，明示試跑區間。指數／跨國估值需求2018起；各來源權限與逐期歷史完整性尚待核實。指標暖機加Benchmark可能需要接近兩個交易年度前置資料，不能只抓一個最長指標窗就宣告全數可用。

主動ETF只自實際成立／揭露日起；不能用法人代理補造成立前持股。MSCI與FactSet的指數家族分開；最新factsheet或歷史圖不證明2018起每天的完整數列。月資料展延日資料只能由VQG產生明示carried_forward、原始observed_at與age的顯示層，不能假造每日新估值。美股第五個指數未確定，保持待指定。

財報完整三表仍遵守現有核准範圍；BVPS等基礎欄位與公告時間另存，D+2生效規則由VQG治理。FactSet EPS來源未指明diluted時保留UNKNOWN；特定研究假設須另標，不改原始資料真義。

## def 07 指標依賴映射與本次驗證

220筆是來源登錄，包含重疊概念，不是220種去重算法。44項完善定義及17項K類以明確規格對位；其他登錄暫用家族級保守需求聯集，尚待逐欄接線驗證。Risk／策略績效還需要VQG自己產生的淨值或交易紀錄，不能要求VDF擷取尚不存在的策略回測成果。

只驗證清單、引用、Parquet重讀與DuckDB metadata查詢；沒有重新擷取市場、盤點本機DB或執行正式行情與回測。公開交付僅含定義／schema及試算介面，不含原始附件、行情、基金實際持股或研報本文。


## def 08 套件檔案與驗證方式

VQG_Indicator_Definition_Matrix_v0102.html可直接開啟，依類別顯示定義、公式、參數、Pros／Cons、改進與滾動Benchmark。check_matrix.mjs為可重跑的介面／定義檢查，在本目錄執行`node check_matrix.mjs`。DuckDB_Metadata_Catalog.sql供已安裝DuckDB的環境建立metadata視圖；不含行情資料或連線設定。VQG_Package_Manifest_v0102.parquet記錄除自身外各檔案的SHA-256。驗證範圍與未通過項見VALIDATION.md。

本包的定義來源雜湊是上游參照，不是目前HTML或Parquet的檔案雜湊；目前檔案完整性依套件manifest核對。型別與真實來源對照後，才可把欄位需求轉成正式資料契約。
