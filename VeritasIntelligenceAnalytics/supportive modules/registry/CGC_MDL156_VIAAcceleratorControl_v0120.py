#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL156_VIAAcceleratorControl v0120 — 薄尾:名冊收 VCGC-REQ358 帶入的 8 支凍結原件(逐檔,自測核 SHA)

2026-12-06 test --quick:CGC_MDL183 v0110 紅 ——「實樹 PY 缺 0」點名 VeritasCeleritas 第 1145 / 1146 / 1147 版與 via_accel_pc_v0100
(VCGC-REQ358 自 via_01_vdf 一字不動帶入、已登交接冊 frozen_sources)。它們是凍結原件:注橋會打破凍結(#728 前例:注了凍結原件,
LAYOUT / NLP 轉紅,#742 還原),加速由鎖冊那一支(第 1148 版,第 3 行帶橋)經 SUP_MDL737 提供。
本版:_ACCEL_EXEMPT · _TREE_EXEMPT 照 v0119 字面值整份抄,一字不動,只增這 8 支「逐檔」條目(不放寬成夾);CGC_MDL183 讀名冊 → py.roster_exempt(INFO 照列),
CGC_MDL158 fix 讀同一份字面值 → 不往這 8 支注橋。自測逐支核對交接冊 frozen_sources 的 sha(LF),對不上即紅(被改過就不准豁免)。
其餘照 v0119。只收 VCGC 呼叫。零網路。不用 TA-Lib。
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

import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEM = "CGC_MDL156_VIAAcceleratorControl"
HANDOFF = HERE / "VIA_Handoff_Continuity_SSOT_v0100.json"


def _vnum(path: Path) -> int:
    m = re.search(r"_v(\d+)$", Path(path).stem)
    return int(m.group(1)) if m else -1


_PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(Path(__file__))), key=_vnum)
_spec = importlib.util.spec_from_file_location(f"{STEM}_prior_for_v{_vnum(Path(__file__)):04d}", _PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
_BASE = PRIOR._BASE

# ---- 名冊(字面值;CGC_MDL183 / CGC_MDL158 以 ast.literal_eval 讀;v0119 全部條目 + 8 支凍結原件)----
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
    ('supportive modules/VeritasCeleritas_v1144.py', 'VCGC-REQ358 自 via_01_vdf 64318cab 一字不動帶入的加速器 / 網路原件(一支大引擎 VeritasCeleritas 第 1148 版的本體鏈):交接冊 frozen_sources 守 SHA(LF);注橋 = 打破凍結(#728 前例);加速由鎖冊那一支(第 3 行帶橋)經 SUP_MDL737 提供;只此一支,不放寬成夾或通則;本版自測逐支核對 frozen_sources sha,對不上即紅'),
    ('supportive modules/VeritasCeleritas_v1145.py', 'VCGC-REQ358 自 via_01_vdf 64318cab 一字不動帶入的加速器 / 網路原件(一支大引擎 VeritasCeleritas 第 1148 版的本體鏈):交接冊 frozen_sources 守 SHA(LF);注橋 = 打破凍結(#728 前例);加速由鎖冊那一支(第 3 行帶橋)經 SUP_MDL737 提供;只此一支,不放寬成夾或通則;本版自測逐支核對 frozen_sources sha,對不上即紅'),
    ('supportive modules/VeritasCeleritas_v1146.py', 'VCGC-REQ358 自 via_01_vdf 64318cab 一字不動帶入的加速器 / 網路原件(一支大引擎 VeritasCeleritas 第 1148 版的本體鏈):交接冊 frozen_sources 守 SHA(LF);注橋 = 打破凍結(#728 前例);加速由鎖冊那一支(第 3 行帶橋)經 SUP_MDL737 提供;只此一支,不放寬成夾或通則;本版自測逐支核對 frozen_sources sha,對不上即紅'),
    ('supportive modules/VeritasCeleritas_v1147.py', 'VCGC-REQ358 自 via_01_vdf 64318cab 一字不動帶入的加速器 / 網路原件(一支大引擎 VeritasCeleritas 第 1148 版的本體鏈):交接冊 frozen_sources 守 SHA(LF);注橋 = 打破凍結(#728 前例);加速由鎖冊那一支(第 3 行帶橋)經 SUP_MDL737 提供;只此一支,不放寬成夾或通則;本版自測逐支核對 frozen_sources sha,對不上即紅'),
    ('supportive modules/VeritasAegisNexus_v1653.py', 'VCGC-REQ358 自 via_01_vdf 64318cab 一字不動帶入的加速器 / 網路原件(一支大引擎 VeritasCeleritas 第 1148 版的本體鏈):交接冊 frozen_sources 守 SHA(LF);注橋 = 打破凍結(#728 前例);加速由鎖冊那一支(第 3 行帶橋)經 SUP_MDL737 提供;只此一支,不放寬成夾或通則;本版自測逐支核對 frozen_sources sha,對不上即紅'),
    ('supportive modules/network/VeritasAegisNexus_v1653.py', 'VCGC-REQ358 自 via_01_vdf 64318cab 一字不動帶入的加速器 / 網路原件(一支大引擎 VeritasCeleritas 第 1148 版的本體鏈):交接冊 frozen_sources 守 SHA(LF);注橋 = 打破凍結(#728 前例);加速由鎖冊那一支(第 3 行帶橋)經 SUP_MDL737 提供;只此一支,不放寬成夾或通則;本版自測逐支核對 frozen_sources sha,對不上即紅'),
    ('supportive modules/via_accel_pc_v0100.py', 'VCGC-REQ358 自 via_01_vdf 64318cab 一字不動帶入的加速器 / 網路原件(一支大引擎 VeritasCeleritas 第 1148 版的本體鏈):交接冊 frozen_sources 守 SHA(LF);注橋 = 打破凍結(#728 前例);加速由鎖冊那一支(第 3 行帶橋)經 SUP_MDL737 提供;只此一支,不放寬成夾或通則;本版自測逐支核對 frozen_sources sha,對不上即紅'),
    ('supportive modules/via_pc_ast_v0100.py', 'VCGC-REQ358 自 via_01_vdf 64318cab 一字不動帶入的加速器 / 網路原件(一支大引擎 VeritasCeleritas 第 1148 版的本體鏈):交接冊 frozen_sources 守 SHA(LF);注橋 = 打破凍結(#728 前例);加速由鎖冊那一支(第 3 行帶橋)經 SUP_MDL737 提供;只此一支,不放寬成夾或通則;本版自測逐支核對 frozen_sources sha,對不上即紅'),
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
    ('supportive modules/VeritasCeleritas_v1144.py', 'VCGC-REQ358 自 via_01_vdf 64318cab 一字不動帶入的加速器 / 網路原件(一支大引擎 VeritasCeleritas 第 1148 版的本體鏈):交接冊 frozen_sources 守 SHA(LF);注橋 = 打破凍結(#728 前例);加速由鎖冊那一支(第 3 行帶橋)經 SUP_MDL737 提供;只此一支,不放寬成夾或通則;本版自測逐支核對 frozen_sources sha,對不上即紅'),
    ('supportive modules/VeritasCeleritas_v1145.py', 'VCGC-REQ358 自 via_01_vdf 64318cab 一字不動帶入的加速器 / 網路原件(一支大引擎 VeritasCeleritas 第 1148 版的本體鏈):交接冊 frozen_sources 守 SHA(LF);注橋 = 打破凍結(#728 前例);加速由鎖冊那一支(第 3 行帶橋)經 SUP_MDL737 提供;只此一支,不放寬成夾或通則;本版自測逐支核對 frozen_sources sha,對不上即紅'),
    ('supportive modules/VeritasCeleritas_v1146.py', 'VCGC-REQ358 自 via_01_vdf 64318cab 一字不動帶入的加速器 / 網路原件(一支大引擎 VeritasCeleritas 第 1148 版的本體鏈):交接冊 frozen_sources 守 SHA(LF);注橋 = 打破凍結(#728 前例);加速由鎖冊那一支(第 3 行帶橋)經 SUP_MDL737 提供;只此一支,不放寬成夾或通則;本版自測逐支核對 frozen_sources sha,對不上即紅'),
    ('supportive modules/VeritasCeleritas_v1147.py', 'VCGC-REQ358 自 via_01_vdf 64318cab 一字不動帶入的加速器 / 網路原件(一支大引擎 VeritasCeleritas 第 1148 版的本體鏈):交接冊 frozen_sources 守 SHA(LF);注橋 = 打破凍結(#728 前例);加速由鎖冊那一支(第 3 行帶橋)經 SUP_MDL737 提供;只此一支,不放寬成夾或通則;本版自測逐支核對 frozen_sources sha,對不上即紅'),
    ('supportive modules/VeritasAegisNexus_v1653.py', 'VCGC-REQ358 自 via_01_vdf 64318cab 一字不動帶入的加速器 / 網路原件(一支大引擎 VeritasCeleritas 第 1148 版的本體鏈):交接冊 frozen_sources 守 SHA(LF);注橋 = 打破凍結(#728 前例);加速由鎖冊那一支(第 3 行帶橋)經 SUP_MDL737 提供;只此一支,不放寬成夾或通則;本版自測逐支核對 frozen_sources sha,對不上即紅'),
    ('supportive modules/network/VeritasAegisNexus_v1653.py', 'VCGC-REQ358 自 via_01_vdf 64318cab 一字不動帶入的加速器 / 網路原件(一支大引擎 VeritasCeleritas 第 1148 版的本體鏈):交接冊 frozen_sources 守 SHA(LF);注橋 = 打破凍結(#728 前例);加速由鎖冊那一支(第 3 行帶橋)經 SUP_MDL737 提供;只此一支,不放寬成夾或通則;本版自測逐支核對 frozen_sources sha,對不上即紅'),
    ('supportive modules/via_accel_pc_v0100.py', 'VCGC-REQ358 自 via_01_vdf 64318cab 一字不動帶入的加速器 / 網路原件(一支大引擎 VeritasCeleritas 第 1148 版的本體鏈):交接冊 frozen_sources 守 SHA(LF);注橋 = 打破凍結(#728 前例);加速由鎖冊那一支(第 3 行帶橋)經 SUP_MDL737 提供;只此一支,不放寬成夾或通則;本版自測逐支核對 frozen_sources sha,對不上即紅'),
    ('supportive modules/via_pc_ast_v0100.py', 'VCGC-REQ358 自 via_01_vdf 64318cab 一字不動帶入的加速器 / 網路原件(一支大引擎 VeritasCeleritas 第 1148 版的本體鏈):交接冊 frozen_sources 守 SHA(LF);注橋 = 打破凍結(#728 前例);加速由鎖冊那一支(第 3 行帶橋)經 SUP_MDL737 提供;只此一支,不放寬成夾或通則;本版自測逐支核對 frozen_sources sha,對不上即紅'),
)

NEW_KEYS = {k for k, _ in _ACCEL_EXEMPT[-8:]}
_BASE._ACCEL_EXEMPT = tuple(_ACCEL_EXEMPT) + PRIOR._P11._readonly_exempt()
_BASE._TREE_EXEMPT = tuple(_TREE_EXEMPT)


def __getattr__(name: str):
    return getattr(PRIOR, name)


def _literal(path: Path, name: str):
    import ast as _ast
    for n in _ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(n, _ast.Assign) and getattr(n.targets[0], "id", "") == name:
            return {k for k, _ in _ast.literal_eval(n.value)}
    return None


def _sha_lf(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def frozen_check() -> list:
    """每支新條目:檔在 · 交接冊 frozen_sources 有登 · sha(LF)相符(帶入後被注橋或改過都會對不上;原件自帶的橋照原樣)。回不合格清單。"""
    frozen = json.loads(HANDOFF.read_text(encoding="utf-8")).get("frozen_sources") or {}
    via = HERE.parent.parent
    bad = []
    for key in sorted(NEW_KEYS):
        p = via / key
        want = frozen.get(key)
        if not p.is_file():
            bad.append((key, "檔不在"))
        elif not want:
            bad.append((key, "frozen_sources 沒登"))
        elif _sha_lf(p) != want:
            bad.append((key, "sha 對不上(被改過 · 含被注橋)"))
    return bad


def selftest() -> int:
    import contextlib
    import io
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}" + (f" · {note}" if note and not cond else ""))

    me = Path(__file__)
    for var in ("_ACCEL_EXEMPT", "_TREE_EXEMPT"):
        prior_keys, keys = _literal(_PRIOR_PATH, var), _literal(me, var)
        chk(f"① {var} 只增:v0119 條目全在 + 8 支逐檔", prior_keys is not None and keys is not None
            and prior_keys <= keys and keys - prior_keys == NEW_KEYS and len(NEW_KEYS) == 8)
    chk("② 新條目全是逐檔(.py 結尾),不放寬成夾", all(k.endswith(".py") for k in NEW_KEYS))
    chk("③ 已裝進 v0110 模組全域", NEW_KEYS <= {k for k, _ in _BASE._ACCEL_EXEMPT} and NEW_KEYS <= {k for k, _ in _BASE._TREE_EXEMPT})
    bad = frozen_check()
    chk("④ 8 支都在 frozen_sources · sha(LF)相符(沒被改、沒被注)", not bad, bad)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = PRIOR.selftest()
    fails = [ln.strip() for ln in buf.getvalue().splitlines() if "[FAIL" in ln]
    chk("⑤ 前版 v0119 鏈自測照過", rc == 0, fails[:3])
    chk("⑥a 加速器真的載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    src = me.read_text(encoding="utf-8")
    chk("⑥ 第 3 行標記 · 加速器橋在 · 不 import TA-Lib · 零網路 · glob 取前版",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "import VIA_SuperAccel_Module" in src
        and not re.search(r"^\s*(import|from)\s+(talib|requests|urllib|socket|http)", src, re.M) and "HERE.glob(STEM" in src)
    print(f"[計] CGC_MDL156_VIAAcceleratorControl v0120 本版 {sum(ok)}/{len(ok)} · {'PASS' if all(ok) else 'FAIL'}")
    return 0 if all(ok) else 2


def main() -> int:
    if sys.argv[1:2] in (["--selftest"], ["selftest"]):
        return selftest()
    return PRIOR.main()


if __name__ == "__main__":
    raise SystemExit(main())
