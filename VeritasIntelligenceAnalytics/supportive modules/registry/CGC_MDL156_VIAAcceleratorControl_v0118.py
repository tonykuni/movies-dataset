#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL156_VIAAcceleratorControl v0118 — 薄尾:名冊補 VCGC 省 Token 工具包裡「發布清冊 SHA 釘住」的 14 支檔

實錄(2026-11-30 容器 doctor / 每日備份 G2):「every live tail .py carries the accelerator bridge」缺 12 支,全在
supportive modules/VCGC_TokenSavingToolkit/{v0300,v0311,v0312,telemetry_v0100}/ —— PR #790/#800/#802 併入的發布包測試檔
(另 v0300 引擎本體與 v0300 一支測試不是尾版、不在分母,一併列名以免換版後冒出)。這 14 支每一支都在同夾
VIA_*Release_Manifest_*.json 裡逐檔釘 sha256;注入加速器橋會打破發布清冊(遙測 runner 的契約就是「照清冊 SHA 載原件」)。
前例:docs/handoff/ai/ · functional modules/VQG/ · supportive modules/agent_os/ 都是「SHA 釘住 → bytes 由清冊守 → 豁免」。
本版:名冊照 v0117 字面值整份抄,一字不動,只增這 14 條「完整路徑」(不放寬成夾或 test_*.py 通則;同夾的 AccelRunner 等
VCGC 自己寫的檔照舊要掛橋)。自測逐支核對清冊 sha:對不上(清冊改了或檔被動了)= 紅,豁免跟著失效。
工具包的檔一個 byte 都不動。其餘照 v0117。只收 VCGC 呼叫。零網路。不用 TA-Lib。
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
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEM = "CGC_MDL156_VIAAcceleratorControl"


def _vnum(path: Path) -> int:
    m = re.search(r"_v(\d+)$", Path(path).stem)
    return int(m.group(1)) if m else -1


_PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(Path(__file__))), key=_vnum)
_spec = importlib.util.spec_from_file_location(f"{STEM}_prior_for_v{_vnum(Path(__file__)):04d}", _PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
_BASE = PRIOR._BASE                      # v0110 全本:runtime_checks / coverage 查的是它的模組全域

# ---- 名冊(字面值;CGC_MDL158 以 ast.literal_eval 讀;v0116 全部條目 + VRN 測試檔一支)----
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
)

NEW_KEYS = tuple("supportive modules/VCGC_TokenSavingToolkit/" + f for f in (
    "v0300/VIA_PanoramaFusion_SuperEngine_v0300.py",
    "v0300/test_panorama_fusion_v0300.py",
    "v0300/test_v0300_workflow.py",
    "v0311/test_guarded_v0311.py",
    "v0311/test_panorama_fusion_v0311.py",
    "v0311/test_resilience_v0311.py",
    "v0311/test_v0311_workflow.py",
    "v0312/test_desktop_v0312.py",
    "v0312/test_guarded_v0312.py",
    "v0312/test_panorama_fusion_v0312.py",
    "v0312/test_resilience_v0312.py",
    "v0312/test_ui_dom_v0312.py",
    "v0312/test_v0312_workflow.py",
    "telemetry_v0100/test_telemetry_autotuner_v0100.py",
))
NEW_KEY = NEW_KEYS[0]
# 前版鏈的自測會順手跑「活樹」覆蓋兩檢(整棵樹的檔有沒有掛橋);那是 status / doctor 的事,不是本版碼的對錯
# (CLAUDE.md「自測不吃本機狀態」;前例 VDF_MDL020_DataPlane v0104 STALE_SIGS)。只認這兩檢與它們往上連鎖的「前版自測 GREEN」行,其他紅照紅。
LIVE_TREE_SIGS = ("every live tail .py carries the accelerator bridge", "批115 VDF 全導入令")
CASCADE_SIGS = ("控制面全檢", "前版 v0112 自測", "前版 v0113 自測", "前版 v0114 自測")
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


def _pinned(rel: str):
    """rel(VIA 根相對)→ (清冊名, 釘的 sha) 或 None:同夾 VIA_*Release_Manifest_*.json 逐檔比對(原檔與 LF 兩種 sha 都認)。"""
    import hashlib
    import json as _json
    via = HERE.parent.parent
    f = via / rel
    if not f.is_file():
        return None
    raw = f.read_bytes()
    have = {hashlib.sha256(raw).hexdigest(), hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()}
    for m in sorted(f.parent.glob("VIA_*Release_Manifest_*.json")):
        try:
            files = _json.loads(m.read_text(encoding="utf-8")).get("files") or []
        except (OSError, ValueError):
            continue
        for e in files:
            n = str(e.get("path") or e.get("name") or "")
            if Path(n).name == f.name and e.get("sha256") in have:
                return m.name, e["sha256"]
    return None


def selftest() -> int:
    ok = []
    chk_accel = VIA_ACCEL is not None

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}" + (f" · {note}" if note and not cond else ""))

    me = Path(__file__)
    for var in ("_ACCEL_EXEMPT", "_TREE_EXEMPT"):
        prior_keys, keys = _literal(_PRIOR_PATH, var), _literal(me, var)
        chk(f"① {var} 只增:v0117 條目全在 + 14 支發布包檔(完整路徑)",
            prior_keys is not None and keys is not None and prior_keys <= keys and set(NEW_KEYS) <= keys and len(keys) == len(prior_keys) + len(NEW_KEYS))
    chk("② 已裝進 v0110 模組全域(runtime / coverage 走本版名冊)",
        set(NEW_KEYS) <= {k for k, _ in _BASE._ACCEL_EXEMPT} and set(NEW_KEYS) <= {k for k, _ in _BASE._TREE_EXEMPT})
    bad = [k for k in NEW_KEYS if _pinned(k) is None]
    chk("③ 每一支豁免檔都還被同夾發布清冊逐檔 SHA 釘住(對不上 = 豁免失效)", not bad, bad[:3])
    ex = lambda rel: any(k in "/" + rel for k, _ in _BASE._ACCEL_EXEMPT)
    tk = "supportive modules/VCGC_TokenSavingToolkit/"
    chk("④ 只豁免這 14 支:同夾 VCGC 自己的檔(AccelRunner · 遙測引擎 v0101 · 工具矩陣)· 其他 test_ 檔 · v0117 前例照舊",
        all(ex(k) for k in NEW_KEYS) and ex("functional modules/VRN/nonstock_core_v0400/test_nonstock_v0400.py")
        and not ex(tk + "telemetry_v0100/VIA_Telemetry_AccelRunner_v0102.py") and not ex(tk + "telemetry_v0100/VIA_Telemetry_AutoTuner_Engine_v0101.py")
        and not ex(tk + "v0311/test_other_v0311.py") and not ex("functional modules/VDF/engine/test_something_v0100.py"))
    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = PRIOR.selftest()
    fails = [ln.strip() for ln in buf.getvalue().splitlines() if "[FAIL" in ln]
    live = [ln for ln in fails if any(sig in ln for sig in LIVE_TREE_SIGS)]
    cascade = [ln for ln in fails if ln not in live and any(sig in ln for sig in CASCADE_SIGS + ("前版 v0116", "前版 v0117"))]
    other = [ln for ln in fails if ln not in live and ln not in cascade]
    for ln in live:
        print(f"   [活樹覆蓋 · 照 status 報,不算本版碼紅] {ln[:200]}")
    chk("⑤ 前版 v0117 鏈自測:碼面全過(只剩活樹覆蓋兩檢的紅與其連鎖行;那兩檢由 status / doctor 照實報)",
        rc == 0 or (live and not other), other[:3])
    chk("⑥a 加速器真的載到(VIA_ACCEL is not None)", chk_accel)
    src = me.read_text(encoding="utf-8")
    chk("⑥ 第 3 行標記 · 加速器橋在 · 不 import TA-Lib · glob 取前版",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "import VIA_SuperAccel_Module" in src
        and not re.search(r"^\s*(import|from)\s+talib", src, re.M) and "HERE.glob(STEM" in src)
    print(f"[計] CGC_MDL156_VIAAcceleratorControl v0118 本版 {sum(ok)}/{len(ok)} · {'PASS' if all(ok) else 'FAIL'}")
    return 0 if all(ok) else 2


def main() -> int:
    if sys.argv[1:2] in (["--selftest"], ["selftest"]):
        return selftest()
    return PRIOR.main()


if __name__ == "__main__":
    raise SystemExit(main())
