#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""擷取鏈 v0100。先導入加速器預算，再串現有引擎。不改舊檔。

順序：AccelNet 執行緒預算 → OCR 文字、表、圖 → 表格 25 種修復 → 財報科目對齊。
有字座標才交給 LayoutTables v0102。套件不在就記 ABSENT，不當通過。
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

ENGINE = "VRN_ENG408_ExtractChain"
VERSION = "v0100"
THREADS = ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "POLARS_MAX_THREADS")


def _via_root(start: Path) -> Path | None:
    for folder in (start, *start.parents):
        if folder.name == "VeritasIntelligenceAnalytics":
            return folder
    return None


def _load(path: Path, key: str):
    spec = importlib.util.spec_from_file_location(key, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[key] = module
    spec.loader.exec_module(module)
    return module


def activate(root: Path | None = None) -> dict:
    """先設小工作預算，再試 AccelNet 與 SuperAccel。加速器缺席不擋後面的引擎。"""
    budget = min(4, max(1, (os.cpu_count() or 2) // 2))
    for key in THREADS:
        try:
            prior = int(os.environ.get(key, budget))
        except ValueError:
            prior = budget
        os.environ[key] = str(min(budget, max(1, prior)))
    applied = {key: int(os.environ[key]) for key in THREADS}
    source = "inline"
    via = _via_root((root or Path(__file__)).resolve())
    boot = (via / "AccelNet_v0101" / "via_boot.py") if via else None
    if boot and boot.is_file():
        module = _load(boot, "via_boot_chain")
        applied = module.activate()
        source = "AccelNet.via_boot"
    superaccel = "ABSENT"
    try:
        import VIA_SuperAccel_Module as bridge
        status = bridge.activate(apply_limits=True)
        superaccel = "OK" if status.get("celeritas") else "NO_BACKEND"
    except Exception:
        superaccel = "ABSENT"
    return {"source": source, "budget": applied, "superaccel": superaccel}


def _norm(value) -> str:
    text = unicodedata.normalize("NFKC", "" if value is None else str(value)).strip()
    text = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", text)
    return re.sub(r"\s+", " ", text).casefold()


def _alias_index(ssot: dict) -> dict:
    index: dict[str, set] = {}

    def add(key, name):
        token = _norm(name)
        if len(token) < 2:
            return
        index.setdefault(token, set()).add(key)

    for section in ("income_statement", "balance_sheet_bridge"):
        for key, spec in (ssot.get(section) or {}).items():
            if not isinstance(spec, dict):
                continue
            add(key, spec.get("zh_canonical"))
            add(key, spec.get("codebook_alias"))
            aliases = spec.get("aliases") or {}
            if isinstance(aliases, dict):
                for names in aliases.values():
                    for name in names or []:
                        add(key, name)
            brokers = spec.get("broker_aliases") or {}
            if isinstance(brokers, dict):
                for names in brokers.values():
                    for name in names or []:
                        add(key, name)
    return {token: keys for token, keys in index.items() if len(keys) == 1}


def align_labels(grid, ssot: dict) -> list:
    index = _alias_index(ssot)
    aligned = []
    for row in grid or []:
        label = row[0] if row else ""
        keys = index.get(_norm(label))
        aligned.append({"label": label, "key": next(iter(keys)) if keys else "", "row": row})
    return aligned


def _find(via: Path | None, here: Path, name: str, relative: str) -> Path | None:
    for path in (here / name, (via / relative) if via else None):
        if path and path.is_file():
            return path
    return None


def run(pdf=None, page: int = 1, table=None, record=None, words=None, seeds=None, lines=None, root: Path | None = None) -> dict:
    here = Path(root or Path(__file__).resolve().parent)
    via = _via_root(here)
    accel = activate(here)
    out = {"engine": ENGINE, "version": VERSION, "accelerator": accel, "stages": []}

    if pdf:
        for lane, filename, call in (
            ("text", "VRN_ENG404_OcrText_v0101.py", "text"),
            ("table", "VRN_ENG405_OcrTable_v0101.py", "table"),
            ("graphic", "VRN_ENG406_OcrGraphic_v0101.py", "graphic"),
        ):
            path = here / filename
            if not path.is_file():
                out["stages"].append({"lane": lane, "state": "ABSENT"})
                continue
            module = _load(path, "chain_" + lane)
            result = module.run(pdf, page)
            out[lane] = result
            out["stages"].append({"lane": lane, "state": result.get("state", ""), "executed": result.get("executed", "")})
            if lane == "table" and table is None:
                tables = result.get("tables") or []
                table = tables[0] if tables else None

    if words is not None:
        layout = _find(via, here, "SUP_MDL743_LayoutTables_v0102.py", "VTK/layout/layout_repair_v0100/SUP_MDL743_LayoutTables_v0102.py")
        if layout is None:
            out["stages"].append({"lane": "layout", "state": "ABSENT"})
        else:
            try:
                module = _load(layout, "chain_layout_v0102")
                recovered = module.def_recover_tables(
                    {"input_sha256": "chain", "layout": {"pages": [{"physical_page": 1, "width": 400, "height": 800}]}},
                    words, lines or [], seeds or [],
                )
                out["layout_tables"] = len(recovered)
                if recovered and table is None:
                    table = [[cell.get("text") for cell in row] for row in recovered[0].get("rows") or []]
                out["stages"].append({"lane": "layout", "state": "OK", "tables": len(recovered)})
            except Exception as error:
                out["stages"].append({"lane": "layout", "state": "ABSENT", "error": error.__class__.__name__})

    cases = _find(via, here, "SUP_MDL743_TableErrorCases_v0100.py", "VTK/layout/layout_repair_v0100/SUP_MDL743_TableErrorCases_v0100.py")
    if table is not None and cases and cases.is_file():
        module = _load(cases, "chain_table_cases")
        repaired = module.repair(table)
        out["table"] = repaired
        out["stages"].append({"lane": "table_cases", "state": "OK", "hits": repaired.get("hit_count", 0)})
        grid = repaired.get("grid") or []
    else:
        grid = table or []
        if table is not None:
            out["stages"].append({"lane": "table_cases", "state": "ABSENT"})

    ssot_path = _find(via, here, "VIA_FinStatement_SSOT_v0101.json", "functional modules/VRN/SSOT/VIA_FinStatement_SSOT_v0101.json")
    if ssot_path is None and via:
        ssot_path = _find(via, here, "VIA_FinStatement_SSOT_v0101.json", "functional modules/VRN/SSOT/VIA_FinStatement_SSOT_v0101.json")
    # 同目錄的 SSOT 子夾
    local_ssot = here / "SSOT" / "VIA_FinStatement_SSOT_v0101.json"
    if local_ssot.is_file():
        ssot_path = local_ssot
    if grid and ssot_path and ssot_path.is_file():
        ssot = json.loads(ssot_path.read_text(encoding="utf-8"))
        out["aligned"] = align_labels(grid, ssot)
        out["stages"].append({"lane": "align", "state": "OK", "mapped": sum(bool(row["key"]) for row in out["aligned"])})
    elif grid:
        out["stages"].append({"lane": "align", "state": "ABSENT"})

    if record is not None:
        engine_path = _find(via, here, "VIA_FinStatement_Engine_v0100.py", "functional modules/VRN/VIA_FinStatement_Engine_v0100.py")
        if engine_path is None:
            out["stages"].append({"lane": "statement", "state": "ABSENT"})
        else:
            module = _load(engine_path, "chain_statement")
            engine = module.VIAFinStatementEngine(ssot_path if ssot_path and ssot_path.is_file() else None)
            period = engine.normalize_record(record)
            out["statement"] = {
                "company_id": period.company_id,
                "fiscal_year": period.fiscal_year,
                "fiscal_season": period.fiscal_season,
                "fields": period.fields,
                "notes": period.derived_notes,
            }
            out["stages"].append({"lane": "statement", "state": "OK"})
    return out


def selftest() -> int:
    ok = []

    def chk(name, cond):
        ok.append(bool(cond))
        print(("OK  " if cond else "FAIL ") + name)

    here = Path(__file__).resolve().parent
    first = run(root=here)
    budget = first["accelerator"]["budget"]
    chk("加速器先設預算，每項不超過 4", all(1 <= value <= 4 for value in budget.values()) and set(budget) == set(THREADS))
    missing = run(pdf="/no/such.pdf", page=1, root=here)
    text = missing.get("text") or {}
    chk("缺檔文字引擎回 ERROR，不丟例外", text.get("state") == "ERROR" or any(step["lane"] == "text" and step["state"] == "ABSENT" for step in missing["stages"]))
    sample = run(table=[["", "2024"], ["營 收", "1 250"]], record={"公司代號": "2330", "年度": "113", "季別": "1", "營業收入": "1,250", "營業成本": "400"}, root=here)
    grid = (sample.get("table") or {}).get("grid") or []
    chk("左上角 ITEM，數字 1250", bool(grid) and grid[0][0] == "ITEM" and grid[1][1] == 1250)
    mapped = {row["key"] for row in sample.get("aligned") or []}
    chk("營收對到 revenue", "revenue" in mapped)
    fields = (sample.get("statement") or {}).get("fields") or {}
    chk("財報引擎算出營收與毛利", fields.get("revenue") == 1250.0 and fields.get("gross_profit") == 850.0)
    chk("民國年轉西元", (sample.get("statement") or {}).get("fiscal_year") == 2024)
    print(f"{sum(ok)}/{len(ok)}")
    return 0 if all(ok) else 1


if __name__ == "__main__":
    raise SystemExit(selftest())
