#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
import importlib.util
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "lesson_compactor.py"
ROOT = SCRIPT.parents[4]
SPEC = importlib.util.spec_from_file_location("lesson_compactor", SCRIPT)
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


def test_real_ledger_cli_and_hash(monkeypatch):
    monkeypatch.syspath_prepend(str(MOD.SUPPORT))
    import VIA_SuperAccel_Module as bridge

    assert bridge.activate(apply_limits=False)["celeritas"] is True
    raw = subprocess.check_output([sys.executable, str(SCRIPT), "環境", "加速器"], cwd=ROOT)
    result = json.loads(raw)
    assert len(result["lessons"]) == 2
    assert len({row["id"] for row in result["lessons"]}) == 2
    assert result["sha256"] == hashlib.sha256(MOD.LEDGER.read_bytes()).hexdigest()


def test_rank_tie_break_and_no_match(tmp_path):
    p = tmp_path / "ledger"
    p.write_text('{"id":"a","problem":"Gate"}\n{"id":"b","fix":"Gate hash"}\n{"id":"c","cause":"gate"}\n')
    assert [s["id"] for s in MOD.compact(p, ["gate", "hash"])["lessons"]] == ["b","c"]
    assert MOD.compact(p, ["xyz"])["lessons"] == []


@pytest.mark.parametrize("content", ["{", "[]", '{"alien":1}'])
def test_bad_data_is_an_error(tmp_path, content):
    p = tmp_path / "ledger"
    p.write_text(content)
    with pytest.raises(ValueError):
        MOD.compact(p, ["gate"])


def test_missing_ledger_and_blank_term(tmp_path):
    p = tmp_path / "unknown"
    with pytest.raises(FileNotFoundError):
        MOD.compact(p, ["gate"])
    with pytest.raises(ValueError):
        MOD.compact(p, [" "])
