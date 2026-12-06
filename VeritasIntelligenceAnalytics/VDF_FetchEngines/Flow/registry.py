"""參數與模塊清單。總經引擎只登記，不在這裡重抓。"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load_params(path=None):
    target = Path(path) if path else ROOT / "VDF_Flow.params.json"
    return json.loads(target.read_text(encoding="utf-8"))


def module_index(params):
    return list(params["ast_modules"].items())
