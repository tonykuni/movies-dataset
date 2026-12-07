# Container validation 2026-12-01

## def 01 檔案與介面驗證

PASS: 32 unique input rows; 220 mapping rows resolve; 1001 raw field requirements; 220 source definition rows; 275 parameters; 34 policies; 16 reviews. Parquet round-trip and DuckDB read counts match. DuckDB_Metadata_Catalog.sql executes and returns 32 raw input requirements.

PASS: node check_matrix.mjs — 220 rows, 44 refined profiles, filters, approval boundaries, offline assets, JavaScript syntax, and net-volume/value input guards. This is a definition/UI test, not a live indicator calculation.

## def 02 治理檢查範圍

VCGC token工具啟用卡6/6；tools rc=1（列出工具卡，未宣告全套成功）；delta rc=0；functions rc=0。handoff check rc=2，局部工作副本缺少VDF／VRN現役入口及Layout模組，整體SDD與席位同步未通過。本提交不跨系統修復、不同步中央冊，也不宣告正式環境已通過。

VIA_ReworkGuard v0107 check --fetch-prs：前置GREEN，仍有GRAY未覆蓋項；13檔暫存檢查GREEN，RED=0、GRAY=1（沒有可比的未合併PR頭）；已提供當時唯一開啟PR #817供比對。未改任何既有引擎或中央冊。此規格包尚未註冊／啟用。

## def 03 尚未執行

NOT RUN: market fetch, local production database audit, Windows integration, numerical indicator validation and backtests. Raw field types and source schemas need real-source validation. SSOT registration and operational activation pending. Container evidence is not Windows closeout acceptance.
