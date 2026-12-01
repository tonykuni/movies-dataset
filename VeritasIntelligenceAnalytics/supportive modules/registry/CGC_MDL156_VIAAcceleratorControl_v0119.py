#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL156_VIAAcceleratorControl v0119 — 薄尾:活樹走訪不進資料根 via_database(主機加速器紅的根因)

實錄(2026-12-01 主機 doctor):「every live tail .py carries the accelerator bridge」tails=2532 missing=230、
「批115 VDF 全導入令」缺 88、「no VDF tail engine reaches the network outside the canonical net tool」raw_only=16。
容器同一版 tails=1956 · 全過。多出來的 576 支尾版全在 <VIA>/via_database/vdf_database/temp/VDF_Manager_v0104/setup_<uuid>/…
—— 舊管理器在資料根暫存夾展開的整份 VDF 程式副本(倉內不追蹤)。它們不是活件,raw_only 那 16 個名字也是這些副本裡的舊檔。
v0110 的 _live_tail_py / _tree_census 用 ROOT.rglob 走整棵樹,資料根也走進去:量錯,而且在 OneDrive 上走一遍實體庫很慢。
本版:
  ① 走訪時名為 via_database 的夾整夾剪掉(os.walk 剪枝,不讀裡面任何檔);_live_tail_py 與 _tree_census 都換成剪枝版,其餘邏輯照 v0110。
  ② 名冊(_ACCEL_EXEMPT · _TREE_EXEMPT)照 v0118 字面值整份抄,一字不動,只增一條 `/via_database/`(給讀字面值的 CGC_MDL158 fix:不往資料根注橋)。
資料根裡的檔一個 byte 都不動、不刪;要清暫存副本是操作員的事(收據點名)。其餘照 v0118。只收 VCGC 呼叫。零網路。不用 TA-Lib。
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0100] SuperAccel 加速器橋(批102 全樹導入令;graceful 零行為變更) =====
try:
    import sys as _sa_sys
    from pathlib import Path as _sa_Path
    _sa_p = _sa_Path(__file__).resolve()
    while _sa_p.parent != _sa_p:
        if (_sa_p / "supportive modules" / "VIA_SuperAccel_Module.py").exists():
            _sa_sys.path.insert(0, str(_sa_p / "supportive modules"))
            break
        _sa_p = _sa_p.parent
    import VIA_SuperAccel_Module as VIA_ACCEL  # noqa: N816
except Exception:
    VIA_ACCEL = None  # graceful:加速器缺席零影響
# ===== [VIA:ACCEL-BRIDGE:END] =====

import importlib.util
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEM = "CGC_MDL156_VIAAcceleratorControl"
DATA_ROOT = "via_database"


def _vnum(path: Path) -> int:
    m = re.search(r"_v(\d+)$", Path(path).stem)
    return int(m.group(1)) if m else -1


_PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(Path(__file__))), key=_vnum)
_spec = importlib.util.spec_from_file_location(f"{STEM}_prior_for_v{_vnum(Path(__file__)):04d}", _PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
_BASE = PRIOR._BASE                      # v0110 全本:runtime_checks / coverage 查的是它的模組全域

# ---- 名冊(字面值;CGC_MDL158 以 ast.literal_eval 讀;v0118 全部條目 + 資料根一條)----
_ACCEL_EXEMPT = (
    ('VIA_HTML_UI', '批647 正典 U/I TEMPLATE:byte-exact 正本,完整性由它自己的 manifest.json(223 筆 sha256)守;注入任何橋都會打破那份完整性,故正本零觸碰優先於全樹導入令。它的驗收走 `via-ui --check`(CGC_MDL160 template 車道),不走全樹雙橋'),
    ('supportive modules/VIA_Central_Governance/', '收容件家族:正本零觸碰,只能用 importlib 讀'),
    ('supportive modules/ssot/VIA_Financial_Institution_SSOT', '正典金融機構 SSOT:READ_ONLY'),
    ('supportive modules/ssot/VIA_FinancialInstitution_Overlay', '正典疊加層:裁定權在操作員'),
    ('/tests/', '測試檔不是引擎,不吃加速器橋'),
    ('/_patches/', '一次性補丁夾:跑完即退場,不是活引擎;不改他人併入的檔'),
    ('supportive modules/intake/', '收容件(supportive 側):凍結來源不改(CLAUDE.md;同 /references/intake/ 與 CGC_MDL183 凍結夾)——只收不掛線'),
    ('functional modules/VRN/intake/', '收容件(VRN 側):凍結來源不改(CLAUDE.md;同 supportive modules/intake/ 與 /references/intake/)——只收不掛線'),
    ('functional modules/VAP/intake/', '收容件(VAP 側;操作員 2026-11-26 裁定「VAP intake 算收容件」):只收不掛線,同 functional modules/VRN/intake/'),
    ('functional modules/VRN/nonstock_core_v0400/test_nonstock_v0400.py', '測試檔(操作員 2026-11-26 裁定「VRN 測試檔當測試檔豁免」):不在 /tests/ 夾、名冊抓不到;只此一支,不放寬成通則'),
    ('/envs/', '第三方虛擬環境:pip 產生的 Scripts/*.py 指令檔(例 pdfminer dumppdf.py / pdf2txt.py)與套件;倉內 envs/ 追蹤檔 0 支、.gitignore **/envs/ —— 不是 VIA 原始碼,絕不注入加速器橋'),
    ('functional modules/VRN/nonstock_v0310/engine/', '操作員原件(非個股摘要器 v0310 引擎)byte-exact:交接冊 frozen_sources 守 SHA;同夾 reuse/vrn2 轉接器照注'),
    ('docs/handoff/ai/', '交接一行 SHA-256 釘住的發布包(VRN2_RoundAll 各版 · VIA_SettleAll 各版 · 入倉原件):bytes 由一行守,注橋 = 打破釘;它們自己都帶第 3 行標記'),
    ('functional modules/VQG/', 'VQG 一行 SHA 釘住(SettleAll PINNED + frozen_sources);bytes 由一行守'),
    ('supportive modules/agent_os/', 'VIA Agent OS 一行 SHA 釘住(SettleAll PINNED);bytes 由一行守;v0102 第 3 行已帶標記'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0300/VIA_PanoramaFusion_SuperEngine_v0300.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0300/test_panorama_fusion_v0300.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0300/test_v0300_workflow.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0311/test_guarded_v0311.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0311/test_panorama_fusion_v0311.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0311/test_resilience_v0311.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0311/test_v0311_workflow.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0312/test_desktop_v0312.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0312/test_guarded_v0312.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0312/test_panorama_fusion_v0312.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0312/test_resilience_v0312.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0312/test_ui_dom_v0312.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0312/test_v0312_workflow.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/telemetry_v0100/test_telemetry_autotuner_v0100.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('/via_database/', '資料根(VDF / VRN 的實體庫、暫存與擷取副本;倉內不追蹤):CLAUDE.md「不掃 via_database 實體檔」。本版走訪時整夾不進去(os.walk 剪枝),名冊這一條給讀字面值的 CGC_MDL158 fix 用,讓它也不往資料根注橋'),
)

_TREE_EXEMPT = (
    ('VIA_HTML_UI', '批647 正典 U/I TEMPLATE:byte-exact 正本,完整性由它自己的 manifest.json(223 筆 sha256)守;注入任何橋都會打破那份完整性,故正本零觸碰優先於全樹導入令。它的驗收走 `via-ui --check`(CGC_MDL160 template 車道),不走全樹雙橋'),
    ('__pycache__', '位元快取,不是原始碼'),
    ('/references/intake/', '收容件:正本零觸碰,只收不掛線'),
    ('RetiredEngines', '已退役:只增不減的墓園,不接回活動調度'),
    ('_backup', '備份副本'),
    ('VIA_Reports', '產物夾,不是原始碼'),
    ('new modules engines', '未納管暫存區:進了 supportive/functional 才算活件'),
    ('.venv', '第三方虛境'),
    ('site-packages', '第三方套件'),
    ('_vdf_envs', '家族虛境'),
    ('quarantine', '隔離區'),
    ('SCOPE_COPY', '凍結範圍副本'),
    ('VIA_Standalone_Package', '打包產物'),
    ('50_Protection_Acceleration', '批180 凍結群:兩支獨立工具不可動'),
    ('_syntaxfix_', '語法修復暫存'),
    ('rename_runs', '改名紀錄'),
    ('rollback', '回滾紀錄'),
    ('_review_quarantine', '覆核隔離'),
    ('package_samples', '樣本'),
    ('_rebuilds_superseded', '已被取代的重建'),
    ('_from_vap_iso_cleanup', 'VAP 隔離清理殘件'),
    ('_inbox_to_classify', '未分類收件匣'),
    ('_sha', '指紋副本'),
    ('evidence', '存證夾'),
    ('docs/history', '歷史文件'),
    ('VeritasAutoPlot_v42_EcoSystem', '外部生態系收容'),
    ('webscraping_dualengine', '外部收容'),
    ('TALib/vendor', 'L50 禁用件:只保留 append-only 稽核'),
    ('/dict/', '字典資料'),
    ('_via_mother_root_reconciliation_runs', '母根對帳紀錄'),
    ('VIA_Central_Governance/', '收容件家族:正本零觸碰,只能用 importlib 讀'),
    ('/tests/', '測試檔不是引擎,不吃加速器橋'),
    ('/_patches/', '一次性補丁夾:跑完即退場,不是活引擎;不改他人併入的檔'),
    ('supportive modules/intake/', '收容件(supportive 側):凍結來源不改,只收不掛線(同 /references/intake/)'),
    ('functional modules/VRN/intake/', '收容件(VRN 側):凍結來源不改,只收不掛線(同 supportive modules/intake/)'),
    ('functional modules/VAP/intake/', '收容件(VAP 側;操作員 2026-11-26 裁定):只收不掛線(同 functional modules/VRN/intake/)'),
    ('functional modules/VRN/nonstock_core_v0400/test_nonstock_v0400.py', '測試檔(操作員 2026-11-26 裁定):不是引擎,不吃加速器橋;只此一支'),
    ('/envs/', '第三方虛擬環境(Windows venv 的 Scripts/ · Lib/;.gitignore **/envs/,倉內追蹤 0 支)'),
    ('functional modules/VRN/nonstock_v0310/engine/', '操作員原件(非個股摘要器 v0310 引擎)byte-exact:交接冊 frozen_sources 守 SHA;同夾 reuse/vrn2 轉接器照注'),
    ('docs/handoff/ai/', '交接一行 SHA-256 釘住的發布包(VRN2_RoundAll 各版 · VIA_SettleAll 各版 · 入倉原件):bytes 由一行守,注橋 = 打破釘;它們自己都帶第 3 行標記'),
    ('functional modules/VQG/', 'VQG 一行 SHA 釘住(SettleAll PINNED + frozen_sources);bytes 由一行守'),
    ('supportive modules/agent_os/', 'VIA Agent OS 一行 SHA 釘住(SettleAll PINNED);bytes 由一行守;v0102 第 3 行已帶標記'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0300/VIA_PanoramaFusion_SuperEngine_v0300.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0300/test_panorama_fusion_v0300.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0300/test_v0300_workflow.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0311/test_guarded_v0311.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0311/test_panorama_fusion_v0311.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0311/test_resilience_v0311.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0311/test_v0311_workflow.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0312/test_desktop_v0312.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0312/test_guarded_v0312.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0312/test_panorama_fusion_v0312.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0312/test_resilience_v0312.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0312/test_ui_dom_v0312.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/v0312/test_v0312_workflow.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('supportive modules/VCGC_TokenSavingToolkit/telemetry_v0100/test_telemetry_autotuner_v0100.py', '發布包一檔一 SHA 釘住(同夾 VIA_*Release_Manifest_*.json):注橋 = 打破發布清冊;加速由同夾 AccelRunner / 工具矩陣的加速入口提供(VCGC-REQ298);只此一支,不放寬成夾或 test_ 通則;自測逐支核對清冊 sha,對不上即紅'),
    ('/via_database/', '資料根(VDF / VRN 的實體庫、暫存與擷取副本;倉內不追蹤):CLAUDE.md「不掃 via_database 實體檔」。本版走訪時整夾不進去(os.walk 剪枝),名冊這一條給讀字面值的 CGC_MDL158 fix 用,讓它也不往資料根注橋'),
)

NEW_KEY = "/via_database/"
_BASE._ACCEL_EXEMPT = tuple(_ACCEL_EXEMPT) + PRIOR._P11._readonly_exempt()
_BASE._TREE_EXEMPT = tuple(_TREE_EXEMPT)
_ORIG_LIVE = _BASE._live_tail_py
_ORIG_CENSUS = _BASE._tree_census
_PRUNED: list = []                       # 最近一次走訪剪掉的資料根(相對 ROOT;收據點名用)


def walk_py(top: Path):
    """top 之下所有 *.py(同 rglob);名為 via_database 的夾整夾不進去(不列、不讀)。"""
    top = Path(top)
    pruned = []
    for dp, dn, fn in os.walk(top):
        keep = []
        for d in dn:
            if d == DATA_ROOT:
                pruned.append(Path(dp, d))
            else:
                keep.append(d)
        dn[:] = keep
        for f in fn:
            if f.endswith(".py"):
                yield Path(dp, f)
    _PRUNED[:] = [str(p.relative_to(top)).replace("\\", "/") for p in pruned]


class _PrunedRoot:
    """只給 v0110 _live_tail_py 用的根:它只呼叫 root.rglob("*.py")。"""

    def __init__(self, root: Path):
        self.root = Path(root)

    def rglob(self, pattern: str):
        if pattern != "*.py":
            raise ValueError(pattern)
        return walk_py(self.root)


def _live_tail_py(root: Path):
    return _ORIG_LIVE(_PrunedRoot(root))


def _tree_census(tails: set) -> dict:
    """同 v0110 _tree_census(分母攤開),但走訪剪掉資料根;另回 pruned(剪掉的資料根夾)。"""
    total = asked = nontail = 0
    byex: dict = {}
    unknown: list = []
    for q in walk_py(_BASE.ROOT):
        total += 1
        sp = str(q).replace("\\", "/")
        hit = next((f for f, _w in _BASE._TREE_EXEMPT if f in sp), None)
        if hit:
            byex[hit] = byex.get(hit, 0) + 1
            continue
        if str(q) in tails:
            asked += 1
        elif re.search(r"_v\d{4}\.py$", q.name):
            nontail += 1
        else:
            unknown.append(sp)
    return {"total": total, "asked": asked, "exempt": byex, "nontail": nontail, "unknown": unknown, "pruned": list(_PRUNED)}


_BASE._live_tail_py = _live_tail_py      # v0110 coverage_checks 以模組全域叫這兩支
_BASE._tree_census = _tree_census


def __getattr__(name: str):
    return getattr(PRIOR, name)


def _literal(path: Path, name: str):
    import ast as _ast
    for n in _ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(n, _ast.Assign) and getattr(n.targets[0], "id", "") == name:
            return {k for k, _ in _ast.literal_eval(n.value)}
    return None


def _fixture(td: Path) -> Path:
    """暫存夾造一棵小樹:一支活件(帶雙橋)+ 資料根裡一份沒掛橋、會生出網的 VDF 副本(主機實錄的形狀)。"""
    via = td / "VIA"
    live = via / "functional modules" / "VDF" / "engine"
    live.mkdir(parents=True)
    (live / "VDF_ENG990_Fx_v0100.py").write_text("# x\n# x\n# [VIA:ACCEL-BRIDGE:v0111]\n# [VIA:NET-BRIDGE:v0100]\nX = 1\n", encoding="utf-8")
    copy = via / DATA_ROOT / "vdf_database" / "temp" / "VDF_Manager_v0104" / "setup_x" / "functional modules" / "VDF" / "engine"
    copy.mkdir(parents=True)
    (copy / "VDF_ENG991_Copy_v0100.py").write_text("import requests\nrequests.get('https://example.invalid')\n", encoding="utf-8")
    (copy / "VDF_MDL002_Legacy.py").write_text("import yfinance as yf\nyf.download('2330.TW')\n", encoding="utf-8")
    return via


def selftest() -> int:
    import contextlib
    import io
    import tempfile
    ok = []
    chk_accel = VIA_ACCEL is not None

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}" + (f" · {note}" if note and not cond else ""))

    me = Path(__file__)
    for var in ("_ACCEL_EXEMPT", "_TREE_EXEMPT"):
        prior_keys, keys = _literal(_PRIOR_PATH, var), _literal(me, var)
        chk(f"① {var} 只增:v0118 條目全在 + 資料根一條", prior_keys is not None and keys is not None
            and prior_keys <= keys and keys - prior_keys == {NEW_KEY})
    chk("② 已裝進 v0110 模組全域(名冊 · 剪枝版走訪兩支)", NEW_KEY in {k for k, _ in _BASE._ACCEL_EXEMPT}
        and NEW_KEY in {k for k, _ in _BASE._TREE_EXEMPT} and _BASE._live_tail_py is _live_tail_py and _BASE._tree_census is _tree_census)
    with tempfile.TemporaryDirectory(prefix="mdl156_v0119_") as td:
        via = _fixture(Path(td))
        old = sorted(q.name for q in _ORIG_LIVE(via))
        new = sorted(q.name for q in _live_tail_py(via))
        chk("③ 負控:v0110 原走訪把資料根副本當尾版(主機 tails 多 576 支的形狀)",
            "VDF_ENG991_Copy_v0100.py" in old and "VDF_MDL002_Legacy.py" in old, old)
        chk("④ 本版:資料根整夾不進去,只剩活件;剪掉的夾點名", new == ["VDF_ENG990_Fx_v0100.py"] and _PRUNED == [DATA_ROOT], (new, _PRUNED))
        hits = []
        spy_live = lambda root: hits.append(("live", Path(root) == Path(_BASE.ROOT))) or []  # noqa: E731
        spy_cen = lambda tails: hits.append(("census", True)) or {"total": 0, "asked": 0, "exempt": {}, "nontail": 0, "unknown": [], "pruned": []}  # noqa: E731
        try:
            _BASE._live_tail_py, _BASE._tree_census = spy_live, spy_cen
            _BASE.coverage_checks()
        finally:
            _BASE._live_tail_py, _BASE._tree_census = _live_tail_py, _tree_census
        chk("⑤ v0110 coverage_checks 叫的是模組全域那兩支(本版剪枝版裝得進去:走訪與分母都經它)",
            ("live", True) in hits and ("census", True) in hits, hits)
        keep_root = _BASE.ROOT
        try:
            _BASE.ROOT = via
            cen = _tree_census({str(q) for q in _live_tail_py(via)})
        finally:
            _BASE.ROOT = keep_root
        chk("⑥ 分母只數活樹:total 1 · 剪掉的資料根點名", cen["total"] == 1 and cen["pruned"] == [DATA_ROOT] and not cen["unknown"], cen)
        os.rename(via / DATA_ROOT, via / "functional modules" / "VDF" / "engine" / "not_data")
        try:
            _BASE.ROOT = via
            again = sorted(q.name for q in _live_tail_py(via))
        finally:
            _BASE.ROOT = keep_root
        chk("⑦ 只剪名字正好是 via_database 的夾:同樣的檔放在別的夾照樣被量到(不放寬)",
            "VDF_ENG991_Copy_v0100.py" in again and "VDF_MDL002_Legacy.py" in again, again)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = PRIOR.selftest()
    fails = [ln.strip() for ln in buf.getvalue().splitlines() if "[FAIL" in ln]
    live = [ln for ln in fails if any(sig in ln for sig in PRIOR.LIVE_TREE_SIGS)]
    other = [ln for ln in fails if ln not in live and not any(s in ln for s in PRIOR.CASCADE_SIGS + ("前版 v0116", "前版 v0117"))]
    for ln in live:
        print(f"   [活樹覆蓋 · 照 status 報,不算本版碼紅] {ln[:200]}")
    chk("⑧ 前版 v0118 鏈自測:碼面全過(活樹覆蓋兩檢由 status / doctor 照實報)", rc == 0 or (live and not other), other[:3])
    chk("⑨a 加速器真的載到(VIA_ACCEL is not None)", chk_accel)
    src = me.read_text(encoding="utf-8")
    chk("⑨ 第 3 行標記 · 加速器橋在 · 不 import TA-Lib · 零網路 · glob 取前版",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "import VIA_SuperAccel_Module" in src
        and not re.search(r"^\s*(import|from)\s+(talib|requests|urllib|socket|http)", src, re.M) and "HERE.glob(STEM" in src)
    print(f"[計] CGC_MDL156_VIAAcceleratorControl v0119 本版 {sum(ok)}/{len(ok)} · {'PASS' if all(ok) else 'FAIL'}")
    return 0 if all(ok) else 2


def main() -> int:
    if sys.argv[1:2] in (["--selftest"], ["selftest"]):
        return selftest()
    return PRIOR.main()


if __name__ == "__main__":
    raise SystemExit(main())
