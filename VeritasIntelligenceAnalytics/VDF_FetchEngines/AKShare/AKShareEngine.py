#!/usr/bin/env python3
"""AKShare / VDF single-file entry. Python 3.11+.
python AKShareEngine.py plan --all
python AKShareEngine.py catalog
python AKShareEngine.py fetch --id index_global_name_table
python AKShareEngine.py ssot
All editable job parameters live in AKShareEngine.params.json.
Time display is only YYYY, YYYY-MM, YYYY-MM-DD, or nQYY (2Q26).
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import importlib
import inspect
import json
import math
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
import uuid
from collections import Counter
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta, timezone
from functools import cache, lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parent
DEFAULT_CONFIG = BASE / "AKShareEngine.params.json"
LOCAL_APIS = {"index_global_name_table", "search"}
OPEN = {"YES", "I_ACCEPT_RESPONSIBLE_SCRAPING"}
SAFE_ID = re.compile(r"[a-z][a-z0-9_]{0,100}\Z")
RESERVED_IDS = {
    "con",
    "prn",
    "aux",
    "nul",
    *(f"com{i}" for i in range(1, 10)),
    *(f"lpt{i}" for i in range(1, 10)),
}
# [VIA:ACCEL-BRIDGE] Optional acceleration when installed inside VIA.
try:
    import VIA_SuperAccel_Module as VIA_ACCEL
except ImportError:
    VIA_ACCEL = None


# ---------- VDF AST definitions, extracted from MDL011 v0100, v0105 and v0102 ----------
def _unparse(node):
    try:
        return ast.unparse(node)
    except Exception:
        return None


def _default_literal(node):
    try:
        return ast.literal_eval(node)
    except Exception:
        return _unparse(node)


def scan_function(fd, module_rel):
    a = fd.args
    params = []
    pos = a.posonlyargs + a.args
    defaults = [None] * (len(pos) - len(a.defaults)) + list(a.defaults)
    for arg, d in zip(pos, defaults):
        params.append(
            {
                "name": arg.arg,
                "annotation": _unparse(arg.annotation) if arg.annotation else None,
                "default": _default_literal(d) if d is not None else None,
                "has_default": d is not None,
            }
        )
    for arg, d in zip(a.kwonlyargs, a.kw_defaults):
        params.append(
            {
                "name": arg.arg,
                "annotation": _unparse(arg.annotation) if arg.annotation else None,
                "default": _default_literal(d) if d is not None else None,
                "has_default": d is not None,
                "kwonly": True,
            }
        )
    doc = ast.get_docstring(fd) or ""
    return {
        "fn": fd.name,
        "module": module_rel,
        "params": params,
        "lineno": fd.lineno,
        "doc_first": doc.strip().splitlines()[0].strip() if doc.strip() else "",
        "returns": _unparse(fd.returns) if fd.returns else None,
    }


def ttl_by_fn_v0105(selection: dict) -> dict:
    """選單 snapshot_ttl_hours_by_fn → {函式: 小時(float)};壞值略過(不猜)。"""
    out = {}
    for k, v in ((selection or {}).get("snapshot_ttl_hours_by_fn") or {}).items():
        try:
            h = float(v)
        except (TypeError, ValueError):
            continue
        if h >= 0:
            out[str(k)] = h
    return out


def apply_tier_v0102(sel: dict, tier: str) -> dict | None:
    """core = 選單本體;其他 tier = 本體 + tiers[tier].extra_fns + extra_rows(併進 overrides[fn].__rows__)。"""
    tiers = sel.pop("tiers", None) or {}
    if tier in ("", "core"):
        return sel
    t = tiers.get(tier)
    if not isinstance(t, dict):
        return None
    sel["fns"] = list(sel.get("fns") or []) + [
        f for f in t.get("extra_fns") or [] if f not in (sel.get("fns") or [])
    ]
    ov = sel.setdefault("overrides", {})
    for fn, rows in (t.get("extra_rows") or {}).items():
        cur = dict(ov.get(fn) or {})
        cur["__rows__"] = list(cur.get("__rows__") or []) + list(rows)
        ov[fn] = cur
    return sel


# ---------- Configuration and source inspection ----------
def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
    ).hexdigest()


def file_hash(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def validate_config(path):
    config = read_json(path)
    if config["schema_version"] != 1:
        raise ValueError("參數冊版本不相容")
    ids = set()
    for job in config["jobs"]:
        key = job["id"]
        if not SAFE_ID.fullmatch(key) or key in ids or key in RESERVED_IDS:
            raise ValueError(f"不合法或重複的資料集 ID {key!r}")
        ids.add(key)
        if not SAFE_ID.fullmatch(job["function"]) or not isinstance(
            job["kwargs"], dict
        ):
            raise ValueError(f"資料集 {key} 的函式名稱或 kwargs 錯誤")
        keys, dates = job.get("keys", []), job.get("date_columns", [])
        for fields in (keys, dates):
            if (
                not isinstance(fields, list)
                or not all(isinstance(k, str) and k for k in fields)
                or len(fields) != len(set(fields))
            ):
                raise ValueError(f"{key} 的欄位契約錯誤")
        if job.get("start_param") and (
            job["start_param"] not in job["kwargs"]
            or job.get("watermark_column") not in dates
            or not keys
        ):
            raise ValueError(f"{key} 增量日期契約不完整")
    run = config["runtime"]
    for key in (
        "request_timeout_seconds",
        "attempts",
        "retry_delay_seconds",
        "overlap_days",
        "snapshot_ttl_hours",
    ):
        n = run[key]
        if (
            isinstance(n, bool)
            or not isinstance(n, (int, float))
            or not math.isfinite(n)
            or n < 0
        ):
            raise ValueError(f"參數範圍錯誤 {key}")
    if (
        not isinstance(run["attempts"], int)
        or run["attempts"] < 1
        or run["request_timeout_seconds"] <= 0
    ):
        raise ValueError("attempts 或 request_timeout_seconds 錯誤")
    if not isinstance(run["overlap_days"], int):
        raise TypeError("overlap_days 須為整數")
    ZoneInfo(run["timezone"])
    return config


@lru_cache(maxsize=1)
def sdk():
    return importlib.import_module("akshare")


@lru_cache(maxsize=1)
def rename_book():
    path = Path(sdk().__file__).parent / "data" / "renames.json"
    return read_json(path) if path.is_file() else {}


def sdk_function(obj):
    return (
        callable(obj)
        and inspect.isfunction(inspect.unwrap(obj))
        and getattr(obj, "__module__", "").startswith("akshare.")
    )


def resolve(name):
    ak = sdk()
    public = vars(ak)
    if sdk_function(public.get(name)):
        return name, "DIRECT"
    book = rename_book()
    replacement = book.get("renamed", {}).get(name)
    if replacement:
        target = replacement[0]
        if sdk_function(public.get(target)):
            return target, "RENAMED"
    if name in book.get("removed", {}):
        return None, "REMOVED"
    return None, "MISSING"


def date_args(kwargs, today):
    tokens = {
        "$today": today.strftime("%Y%m%d"),
        "$yesterday": (today - timedelta(days=1)).strftime("%Y%m%d"),
        "$year": str(today.year),
    }
    return {
        key: tokens.get(value, value) if isinstance(value, str) else value
        for key, value in kwargs.items()
    }


def inspect_job(job, today):
    source = job["function"]
    target, status = resolve(source)
    alt = job.get("reviewed_equivalent")
    if target is None and alt and sdk_function(vars(sdk()).get(alt)):
        target, status = alt, "REVIEWED_EQUIVALENT"
    result = {
        "id": job["id"],
        "requested": source,
        "function": target,
        "resolution": status,
        "group": job["group"],
        "label": job["label"],
    }
    if target is None:
        result["status"] = status
        return result
    signature = inspect.signature(vars(sdk())[target])
    args = date_args(job["kwargs"], today)
    try:
        signature.bind(**args)
    except TypeError as exc:
        result.update(status="INVALID_PARAMS", error=str(exc))
        return result
    result.update(status="SIGNATURE_OK", kwargs=args, signature=str(signature))
    return result


@cache
def module_nodes(filename):
    tree = ast.parse(Path(filename).read_text(encoding="utf-8-sig"), filename=filename)
    return {
        node.name: node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    }


def inventory():
    """Follow actual exports before AST lookup, so duplicate def names in different files stay distinct."""
    root = Path(sdk().__file__).parent
    result = []
    for name, obj in sorted(vars(sdk()).items()):
        if (
            name.startswith("_")
            or not callable(obj)
            or not getattr(obj, "__module__", "").startswith("akshare.")
        ):
            continue
        target = inspect.unwrap(obj)
        file = inspect.getsourcefile(target)
        node = module_nodes(file).get(target.__name__) if file else None
        try:
            signature = str(inspect.signature(obj))
        except (TypeError, ValueError):
            signature = None
        row = {
            "name": name,
            "kind": "class" if inspect.isclass(obj) else "function",
            "signature": signature,
            "module": obj.__module__,
            "description": (inspect.getdoc(obj) or "").split("\n")[0],
            "ast_line": None,
            "parameters": None,
        }
        if isinstance(node, ast.ClassDef):
            row["ast_line"] = node.lineno
        elif node:
            record = scan_function(node, Path(file).relative_to(root).as_posix())
            row.update(
                ast_line=record["lineno"],
                parameters=json.dumps(record["params"], ensure_ascii=False),
            )
        result.append(row)
    return result


def engine_module_map(config):
    """Index complete function definitions and direct calls by configured section boundaries."""
    source = Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    definitions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    sections = sorted(
        (definitions[first].lineno, label)
        for label, first in config["ast_modules"].items()
    )
    if sections[0][0] != min(n.lineno for n in definitions.values()):
        raise ValueError("AST 分區未涵蓋第一個定義")
    modules = {label: [] for _, label in sections}
    for name, node in definitions.items():
        label = next(
            label for start, label in reversed(sections) if start <= node.lineno
        )
        calls = sorted(
            {
                n.func.id
                for n in ast.walk(node)
                if isinstance(n, ast.Call)
                and isinstance(n.func, ast.Name)
                and n.func.id in definitions
            }
        )
        modules[label].append(
            {
                "name": name,
                "line": min([node.lineno] + [d.lineno for d in node.decorator_list]),
                "end_line": node.end_lineno,
                "calls": calls,
                "ast_sha256": hashlib.sha256(
                    ast.dump(node, include_attributes=False).encode()
                ).hexdigest(),
            }
        )
    return {
        "engine_sha256": file_hash(__file__),
        "function_count": len(definitions),
        "modules": modules,
    }


# ---------- Publication, locking and revision handling ----------
@contextmanager
def series_lock(directory):
    """SQLite OS locking is released automatically after interruption, including on Windows."""
    directory.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(directory / "writer.sqlite", timeout=0)
    try:
        con.execute("BEGIN IMMEDIATE")
        yield
    finally:
        con.close()


def read_current(directory):
    pointer = directory / "current.json"
    if not pointer.exists():
        return None
    meta = read_json(pointer)
    if not re.fullmatch(r"[a-f0-9]{32}", meta["generation"]):
        raise ValueError("版本指標損壞")
    for suffix in ("parquet", "csv"):
        path = directory / meta["generation"] / f"data.{suffix}"
        if file_hash(path) != meta["sha256"][suffix]:
            raise ValueError(f"現有 {suffix} 檔案雜湊不符")
    return meta


def normalize(frame, job):
    import pandas as pd

    if not isinstance(frame, pd.DataFrame) or frame.empty or not len(frame.columns):
        raise ValueError("EMPTY_OR_NON_TABULAR")
    if not frame.columns.is_unique or not all(
        isinstance(col, str) for col in frame.columns
    ):
        raise ValueError("欄名重複或不是文字")
    frame = frame.copy()
    if not isinstance(frame.index, pd.RangeIndex) and not frame.index.equals(
        pd.RangeIndex(len(frame))
    ):
        frame = frame.reset_index()
    for column in set(job.get("keys", [])) | set(job.get("date_columns", [])):
        if column not in frame.columns:
            raise ValueError(f"缺少必要欄位 {column}")
    for column in job.get("date_columns", []):
        values = frame[column]
        if pd.api.types.is_numeric_dtype(values):
            values = values.astype("Int64").astype("string")
            if not values.dropna().str.fullmatch(r"\d{8}").all():
                raise ValueError(f"數字日期格式不符 YYYYMMDD {column}")
        frame[column] = pd.to_datetime(values, errors="raise", format="mixed").dt.date
    frame = frame.drop_duplicates(ignore_index=True)
    keys = job.get("keys", [])
    if keys and (frame[keys].isna().any().any() or frame.duplicated(keys).any()):
        raise ValueError("複合鍵空值或同一批有互相衝突的鍵值")
    return frame


def merge_incoming(frame, previous, keys):
    import pandas as pd

    if previous is None or not keys:
        return frame
    if set(previous.columns) != set(frame.columns):
        raise ValueError("歷史與新批次欄位不相容")
    frame = pd.concat([previous, frame], ignore_index=True)
    return frame.drop_duplicates(keys, keep="last").sort_values(
        keys, kind="stable", ignore_index=True
    )


def publish(frame, directory, run, *, job, fingerprint, version, function, asof):
    """A reader gets either the previous complete pair or the new complete pair."""
    import pyarrow.parquet as pq

    gen = uuid.uuid4().hex
    dest = directory / gen
    dest.mkdir()
    parq, csv = dest / "data.parquet", dest / "data.csv"
    frame.to_parquet(
        parq,
        engine="pyarrow",
        index=False,
        compression=run["parquet_compression"],
        write_page_index=True,
    )
    schema = pq.ParquetFile(parq)
    if schema.metadata.num_rows != len(frame) or schema.schema_arrow.names != list(
        frame
    ):
        raise ValueError("Parquet 回讀結構錯誤")
    export = frame.copy(deep=False)
    from datetime import date as date_type

    for col in frame:
        first = frame[col].first_valid_index()
        if col in job.get("date_columns", []) or (
            first is not None and type(frame.at[first, col]) is date_type
        ):
            export[col] = frame[col].map(
                lambda value: (
                    value.strftime(run["csv_date_format"])
                    if isinstance(value, date_type)
                    else value
                )
            )
    export.to_csv(csv, index=False, encoding=run["csv_encoding"], lineterminator="\n")
    stamp = datetime.now(UTC).isoformat()
    meta = {
        "dataset": job["id"],
        "generation": gen,
        "rows": len(frame),
        "columns": list(frame),
        "function": function,
        "akshare_version": version,
        "contract": fingerprint,
        "asof": asof,
        "completed_at": stamp,
        "sha256": {"parquet": file_hash(parq), "csv": file_hash(csv)},
    }
    watermark = job.get("watermark_column")
    if watermark:
        meta["last_date"] = frame[watermark].max().isoformat()
    point = dest / "receipt.json"
    point.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    temp = directory / (gen + ".tmp")
    temp.write_bytes(point.read_bytes())
    os.replace(temp, directory / "current.json")
    return meta


# ---------- SDK calls in bounded subprocesses ----------
def gate_open(env=None):
    env = os.environ if env is None else env
    return env.get("VIA_NET_CONSENT") == "YES" and env.get("VIA_SCRAPE_CONSENT") in OPEN


def worker(request):
    import pandas as pd

    name = request["name"]
    if name not in LOCAL_APIS and not gate_open():
        raise PermissionError("VIA 網路或擷取同意閘尚未開啟")
    obj = vars(sdk()).get(name)
    if (
        not sdk_function(obj)
        or not name.isidentifier()
        or name.startswith("_")
        or not obj.__module__.startswith("akshare.")
    ):
        raise ValueError("不是 AKShare 公開函式")
    frame = obj(**request["kwargs"])
    if not isinstance(frame, pd.DataFrame) or frame.empty:
        raise ValueError("EMPTY_OR_NON_TABULAR")
    # Preserve named or meaningful indexes, including the NBS indicator dimension.
    if not isinstance(frame.index, pd.RangeIndex) or frame.index.name is not None:
        frame = frame.reset_index()
    frame.to_parquet(request["path"], index=False, engine="pyarrow")


def fetch_frame(name, kwargs, run, tempdir):
    import pandas as pd

    if name not in LOCAL_APIS and not gate_open():
        raise PermissionError("VIA 網路或擷取同意閘尚未開啟")
    request = {
        "name": name,
        "kwargs": kwargs,
        "path": str(Path(tempdir) / "incoming.parquet"),
    }
    for attempt in range(run["attempts"]):
        try:
            child = subprocess.run(
                [sys.executable, __file__, "_worker"],
                check=False,
                input=json.dumps(request),
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                timeout=run["request_timeout_seconds"],
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            )
            if child.returncode:
                detail = child.stderr.strip().splitlines()
                raise RuntimeError(
                    detail[-1][:400] if detail else f"worker rc={child.returncode}"
                )
            return pd.read_parquet(request["path"], engine="pyarrow")
        except (subprocess.TimeoutExpired, RuntimeError):
            if attempt + 1 == run["attempts"]:
                raise
            time.sleep(run["retry_delay_seconds"] * (2**attempt))


def fetch_windows(job, kwargs):
    span = job.get("window_days")
    if span is None:
        yield kwargs
        return
    start_key = job["start_param"]
    start = date.fromisoformat(kwargs[start_key])
    end = date.fromisoformat(kwargs["end_date"])
    if start > end or not isinstance(span, int) or span < 1:
        raise ValueError("日期區間或 window_days 無效")
    while start <= end:
        stop = min(end, start + timedelta(days=span - 1))
        yield dict(
            kwargs,
            **{
                start_key: start.strftime("%Y%m%d"),
                "end_date": stop.strftime("%Y%m%d"),
            },
        )
        start = stop + timedelta(days=1)


def run_job(job, plan, run, root, today, force=False, provider=fetch_frame):
    import pandas as pd

    if plan["status"] != "SIGNATURE_OK":
        return dict(plan)
    name, kwargs = plan["function"], dict(plan["kwargs"])
    directory = root / job["id"]
    with series_lock(directory):
        meta = read_current(directory)
        # An SDK migration, change of symbol, keys, adjustment or serialization contract invalidates TTL.
        # Daily tokens stay in the contract. The pointing generation additionally records their resolved values.
        dimensions = {
            k: job.get(k)
            for k in (
                "function",
                "kwargs",
                "keys",
                "date_columns",
                "start_param",
                "watermark_column",
                "window_days",
            )
        }
        fingerprint = digest(
            [
                dimensions,
                name,
                sdk().__version__,
                run["csv_date_format"],
                run["csv_encoding"],
                run["parquet_compression"],
            ]
        )
        same = bool(meta and meta["contract"] == fingerprint)
        daily = {
            k: kwargs[k]
            for k, v in job["kwargs"].items()
            if isinstance(v, str) and v.startswith("$")
        }
        ttl = ttl_by_fn_v0105(run).get(job["function"], run["snapshot_ttl_hours"])
        if same and not force and meta["asof"] == daily:
            age = (
                datetime.now(UTC)
                - datetime.fromisoformat(meta.get("checked_at", meta["completed_at"]))
            ).total_seconds()
            if 0 <= age < ttl * 3600:
                return {
                    "id": job["id"],
                    "status": "CACHED",
                    "rows": meta["rows"],
                    "generation": meta["generation"],
                }
        start = job.get("start_param")
        # qfq can restate the complete price history after a corporate action.
        if start and same and not force and kwargs.get("adjust") not in ("qfq", "hfq"):
            floor = date.fromisoformat(str(kwargs[start]))
            overlap = date.fromisoformat(meta["last_date"]) - timedelta(
                days=run["overlap_days"]
            )
            kwargs[start] = max(floor, min(today, overlap)).strftime("%Y%m%d")
        with tempfile.TemporaryDirectory(prefix="akshare-") as tmp:
            parts = [
                normalize(provider(name, window, run, tmp), job)
                for window in fetch_windows(job, kwargs)
            ]
            frame = (
                normalize(pd.concat(parts, ignore_index=True), job)
                if len(parts) > 1
                else parts[0]
            )
        keys = job.get("keys", [])
        previous = (
            pd.read_parquet(
                directory / meta["generation"] / "data.parquet", engine="pyarrow"
            )
            if same
            else None
        )
        if previous is not None and keys and kwargs.get("adjust") in ("qfq", "hfq"):
            old_keys = pd.MultiIndex.from_frame(previous[keys])
            if not old_keys.isin(pd.MultiIndex.from_frame(frame[keys])).all():
                raise ValueError("復權資料回傳歷史縮短，保留上一版")
        merge_previous = (
            previous
            if name not in LOCAL_APIS and kwargs.get("adjust") not in ("qfq", "hfq")
            else None
        )
        frame = merge_incoming(frame, merge_previous, keys)
        if keys:
            frame = frame.sort_values(keys, kind="stable", ignore_index=True)
        if previous is not None and frame.equals(previous):
            meta.update(checked_at=datetime.now(UTC).isoformat(), asof=daily)
            temp = directory / (uuid.uuid4().hex + ".tmp")
            temp.write_text(
                json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            os.replace(temp, directory / "current.json")
            return {
                "id": job["id"],
                "status": "UNCHANGED",
                "rows": len(frame),
                "generation": meta["generation"],
            }
        receipt = publish(
            frame,
            directory,
            run,
            job=job,
            fingerprint=fingerprint,
            version=sdk().__version__,
            function=name,
            asof=daily,
        )
        return {
            "id": job["id"],
            "status": "WRITTEN",
            "rows": receipt["rows"],
            "generation": receipt["generation"],
            "function": name,
            "kwargs": kwargs,
        }


# ---------- Pinned VDF compatibility entry ----------
def verified_originals(config):
    originals = BASE / "originals"
    if not originals.is_dir():
        raise FileNotFoundError("此指令需要完整 ZIP 內的 originals 目錄")
    for rel, expected in config["sources"]["original_file_sha256"].items():
        if file_hash(originals / rel) != expected:
            raise ValueError(f"GitHub 原始檔核對失敗 {rel}")
    return originals


def mirror_vdf_parts(store, csv_root, run):
    """VAKE files are immutable parts. Recover a missing CSV independently of the network."""
    import pandas as pd

    completed = 0
    for part in sorted(store.rglob("part_*.parquet")):
        dest = (csv_root / part.relative_to(store)).with_suffix(".csv")
        if dest.exists():
            continue
        frame = pd.read_parquet(part, engine="pyarrow")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            dir=dest.parent, delete=False, suffix=".tmp"
        ) as stream:
            temp = Path(stream.name)
        try:
            for column in frame:
                first = frame[column].first_valid_index()
                if first is not None and type(frame.at[first, column]) is date:
                    frame[column] = frame[column].map(
                        lambda x: (
                            x.strftime(run["csv_date_format"]) if type(x) is date else x
                        )
                    )
            frame.to_csv(
                temp,
                index=False,
                encoding=run["csv_encoding"],
                date_format=run["csv_date_format"],
            )
            os.replace(temp, dest)
        finally:
            temp.unlink(missing_ok=True)
        completed += 1
    return completed


def run_vdf_child(command, env, selected):
    """Bind the receipt to the child report, including the all-fresh rc=2 from MDL011."""
    root = Path(env["VAKE_ROOT"])
    run_id = None
    with subprocess.Popen(
        command,
        env=env,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    ) as child:
        for line in child.stdout:
            print(line, end="", flush=True)
            if line.startswith('{"run_id"'):
                summary = json.loads(line)
                if re.fullmatch(r"RUN_[0-9]{8}_[0-9]{6}", summary["run_id"]):
                    run_id = summary["run_id"]
        raw = child.wait()
    if not run_id:
        return raw, raw or 2
    report = read_json(root / "runs" / run_id / "progress.json")
    tasks = report["tasks"]
    if (
        report["run_id"] != run_id
        or report["status"] != "finished"
        or report["done"] != report["total"]
        or not tasks
    ):
        return raw, raw or 2
    if {task["fn"] for task in tasks} != set(selected) or any(
        task["status"] not in ("FRESH", "OK") for task in tasks
    ):
        return raw, raw or 2
    if raw == 2 and report["skipped_fresh"] == report["total"] and report["calls"] == 0:
        existing = {
            (part.parents[1].name, part.parent.name)
            for part in (root / "store").glob("*/*/*/part_*.parquet")
        }
        if all(tuple(t["key"].split("|")) in existing for t in tasks):
            return raw, 0
    return raw, raw


def vdf_dispatch(cmd, args, config, root):
    source = verified_originals(config)
    fetcher = source / "VDF_MDL011_AkshareFetcher_v0105.py"
    probe = source / "engine" / "VDF_ENG110_AKShareProbe_v0103.py"
    env = {**os.environ, "VAKE_ROOT": str(root / "vake"), "PYTHONIOENCODING": "utf-8"}
    if cmd == "vdf-selftest":
        outcomes = [
            subprocess.run(
                [sys.executable, str(path), "--selftest"], env=env, check=False
            ).returncode
            for path in (fetcher, probe)
        ]
        return max(outcomes)
    sel = apply_tier_v0102(read_json(source / config["vdf_selection_file"]), args.tier)
    if sel is None:
        raise ValueError(f"未知的 VDF tier {args.tier}")
    wanted = set(sel["fns"])
    if args.group:
        if args.group not in sel["groups"]:
            raise ValueError(f"未知的 VDF group {args.group}")
        wanted.intersection_update(sel["groups"][args.group])
    names = {}
    skipped = {}
    for name in sorted(wanted):
        target, reason = resolve(name)
        if target:
            names[name] = target
        else:
            skipped[name] = reason
    print(
        json.dumps(
            {
                "requested": len(wanted),
                "resolved": len(set(names.values())),
                "unavailable": skipped,
            },
            ensure_ascii=False,
        ),
        flush=True,
    )
    if not names:
        return 2
    if cmd == "vdf-fetch" and set(names.values()) - LOCAL_APIS and not gate_open():
        print("VIA 網路或擷取同意閘尚未開啟", file=sys.stderr)
        return 2
    # This intermediate selection is written only to a temp file; the vendored selection is immutable.
    sel["fns"] = list(dict.fromkeys(names.values()))
    for field in ("overrides", "snapshot_ttl_hours_by_fn"):
        revised = {}
        for name, val in sel.get(field, {}).items():
            if name in names:
                new = names[name]
                if new in revised and revised[new] != val:
                    raise ValueError(f"VDF 多個舊名稱的參數衝突 {new}")
                revised[new] = val
        sel[field] = revised
    sel["groups"] = {
        group: list(dict.fromkeys(names[n] for n in members if n in names))
        for group, members in sel["groups"].items()
    }
    if args.tier != "core" and not args.group:
        sel["groups"]["tier_extra"] = [
            n for n in sel["fns"] if not any(n in g for g in sel["groups"].values())
        ]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "selection.json"
        path.write_text(json.dumps(sel, ensure_ascii=False), encoding="utf-8")
        # A fresh SDK version has a different AST registry.
        env["VAKE_ROOT"] = str(root / "vake" / sdk().__version__)
        with series_lock(Path(env["VAKE_ROOT"])):
            command = [
                sys.executable,
                str(fetcher),
                "deep-macro",
                "--selection",
                str(path),
            ]
            if cmd == "vdf-plan":
                return subprocess.run(
                    [*command, "--plan"], env=env, check=False
                ).returncode
            # For the actual run return a nonzero result for any provider failure.
            sel["fail_tolerance"] = 0
            path.write_text(json.dumps(sel, ensure_ascii=False), encoding="utf-8")
            raw, rc = run_vdf_child(command, env, sel["fns"])
            vake = Path(env["VAKE_ROOT"])
            mirrored = mirror_vdf_parts(vake / "store", vake / "csv", config["runtime"])
            print(
                json.dumps(
                    {
                        "vdf_returncode": raw,
                        "effective_returncode": rc or (2 if skipped else 0),
                        "new_csv_parts": mirrored,
                        "unavailable": len(skipped),
                    }
                )
            )
            return rc or (2 if skipped else 0)


# ---------- SSOT period and cross-engine synonym map ----------
_Q_TOKEN = re.compile(
    r"^(?:(?P<y4>\d{4})[-_/]?[Qq](?P<q1>[1-4])|(?P<q2>[1-4])[Qq](?P<y2>\d{2}|\d{4}))$"
)
_CN_MONTH = re.compile(r"^(?P<y>\d{4})年(?P<m>\d{1,2})月")
_CN_Q = re.compile(r"^(?P<y>\d{4})年(?:第)?(?P<q>[1-4一二三四])(?:季度|季)")
_YMD = re.compile(r"^(?P<y>\d{4})[-/](?P<m>\d{1,2})[-/](?P<d>\d{1,2})")
_YM = re.compile(r"^(?P<y>\d{4})[-/](?P<m>\d{1,2})$")
_Y = re.compile(r"^(?P<y>\d{4})$")
_COMPACT = re.compile(r"^(?P<y>\d{4})(?P<m>\d{2})(?P<d>\d{2})$")
_CN_Q_DIGIT = {"一": "1", "二": "2", "三": "3", "四": "4"}
_TIME_FORMAT = {"Y": "YYYY", "M": "YYYY-MM", "D": "YYYY-MM-DD", "Q": "nQYY"}
_DATE_ALIASES = ("日期", "时间", "時間", "date", "Date", "trade_date")
_VALUE_ALIASES = ("今值", "现值", "現值", "收盘", "收盤", "close", "value")
_FORECAST_ALIASES = ("预测值", "預測值", "预期", "預期", "forecast")
_PREVIOUS_ALIASES = ("前值", "previous")


def parse_to_timestamp(raw):
    import pandas as pd

    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return pd.NaT
    if isinstance(raw, pd.Timestamp):
        return raw
    if hasattr(raw, "year") and hasattr(raw, "month") and not isinstance(raw, str):
        try:
            return pd.Timestamp(raw)
        except (ValueError, TypeError):
            return pd.NaT
    text = str(raw).strip()
    if not text or text.lower() in {"nat", "nan", "none"}:
        return pd.NaT
    compact = text.replace(" ", "")
    matched = _Q_TOKEN.match(compact)
    if matched:
        if matched.group("y4"):
            year, quarter = int(matched.group("y4")), int(matched.group("q1"))
        else:
            quarter = int(matched.group("q2"))
            year_text = matched.group("y2")
            year = int(year_text) if len(year_text) == 4 else 2000 + int(year_text)
        return pd.Timestamp(year=year, month=(quarter - 1) * 3 + 1, day=1)
    matched = _CN_Q.match(compact)
    if matched:
        quarter = int(_CN_Q_DIGIT.get(matched.group("q"), matched.group("q")))
        return pd.Timestamp(year=int(matched.group("y")), month=(quarter - 1) * 3 + 1, day=1)
    matched = _CN_MONTH.match(compact)
    if matched:
        return pd.Timestamp(year=int(matched.group("y")), month=int(matched.group("m")), day=1)
    matched = _COMPACT.match(compact)
    if matched:
        return pd.Timestamp(
            year=int(matched.group("y")),
            month=int(matched.group("m")),
            day=int(matched.group("d")),
        )
    matched = _YMD.match(compact)
    if matched:
        return pd.Timestamp(
            year=int(matched.group("y")),
            month=int(matched.group("m")),
            day=int(matched.group("d")),
        )
    matched = _YM.match(compact)
    if matched:
        return pd.Timestamp(year=int(matched.group("y")), month=int(matched.group("m")), day=1)
    matched = _Y.match(compact)
    if matched:
        return pd.Timestamp(year=int(matched.group("y")), month=1, day=1)
    return pd.to_datetime(text, errors="coerce")


def format_period(raw, grain, lag_months=0):
    """Unified display: YYYY, YYYY-MM, YYYY-MM-DD, or nQYY such as 2Q26."""
    import pandas as pd

    stamp = parse_to_timestamp(raw)
    if pd.isna(stamp):
        return None
    if lag_months:
        stamp = stamp - pd.DateOffset(months=int(lag_months))
    grain = str(grain or "M").upper()
    if grain == "Y":
        return f"{stamp.year:04d}"
    if grain == "D":
        return f"{stamp.year:04d}-{stamp.month:02d}-{stamp.day:02d}"
    if grain == "Q":
        quarter = (stamp.month - 1) // 3 + 1
        return f"{quarter}Q{stamp.year % 100:02d}"
    if grain != "M":
        raise ValueError(f"不支援的時間粒度 {grain}")
    return f"{stamp.year:04d}-{stamp.month:02d}"


def period_sort_key(period):
    import pandas as pd

    stamp = parse_to_timestamp(period)
    if pd.isna(stamp):
        return None
    return f"{stamp.year:04d}-{stamp.month:02d}-{stamp.day:02d}"


def _assert_period_contract():
    expected = {
        ("2026-05-02", "Q", 0): "2Q26",
        ("2Q26", "Q", 0): "2Q26",
        ("2026Q2", "Q", 0): "2Q26",
        ("2026-11-03", "M", 0): "2026-11",
        ("2026-11-03", "D", 0): "2026-11-03",
        ("2026-11-03", "Y", 0): "2026",
        ("2008年01月", "M", 0): "2008-01",
        ("20261204", "D", 0): "2026-12-04",
        ("2026年第二季", "Q", 0): "2Q26",
    }
    for (raw, grain, lag), want in expected.items():
        got = format_period(raw, grain, lag)
        if got != want:
            raise ValueError(f"期間格式契約失敗 {raw!r} {grain} -> {got!r} != {want!r}")


def _pick_column(columns, preferred, aliases):
    names = list(columns)
    for name in preferred or []:
        if name in names:
            return name
    for name in aliases:
        if name in names:
            return name
    return None


def load_ssot(config):
    import pandas as pd

    jobs = {job["id"]: job for job in config["jobs"]}
    specs = config.get("ssot") or []
    if not specs:
        raise ValueError("參數冊缺少 ssot")
    bindings = []
    synonyms = []
    errors = []
    seen_token = {}
    seen_job = {}

    def claim(token, canonical, kind):
        if token is None or token == "":
            return
        token = str(token)
        previous = seen_token.get(token)
        if previous and previous != canonical:
            errors.append(f"同義字衝突 {token!r}: {previous} / {canonical}")
            return
        seen_token[token] = canonical
        synonyms.append({"token": token, "canonical_id": canonical, "kind": kind})

    for spec in specs:
        canonical = spec["canonical_id"]
        grain = str(spec["grain"]).upper()
        if grain not in _TIME_FORMAT:
            errors.append(f"{canonical} 粒度必須是 Y/M/D/Q")
            continue
        claim(canonical, canonical, "canonical")
        claim(spec.get("name_zh"), canonical, "name")
        claim(spec.get("name_en"), canonical, "name")
        for token in spec.get("synonyms") or []:
            claim(token, canonical, "name")
        for binding in spec.get("engines") or []:
            engine = binding.get("engine") or "akshare"
            job_id = binding.get("job_id")
            series_id = binding.get("series_id")
            if engine == "akshare":
                if job_id not in jobs:
                    errors.append(f"{canonical} 找不到 AKShare job {job_id}")
                    continue
                if job_id in seen_job:
                    errors.append(f"job {job_id} 同時屬於 {seen_job[job_id]} 與 {canonical}")
                    continue
                seen_job[job_id] = canonical
                claim(job_id, canonical, "job")
                ref = job_id
            else:
                if not series_id:
                    errors.append(f"{canonical} 的 {engine} 缺少 series_id")
                    continue
                claim(series_id, canonical, "series")
                ref = series_id
            bindings.append(
                {
                    "canonical_id": canonical,
                    "name_zh": spec.get("name_zh") or "",
                    "name_en": spec.get("name_en") or "",
                    "grain": grain,
                    "time_format": _TIME_FORMAT[grain],
                    "unit": spec.get("unit") or "",
                    "engine": engine,
                    "ref": ref,
                    "job_id": job_id or "",
                    "series_id": series_id or "",
                    "lag_months": int(binding.get("lag_months") or 0),
                    "transform": binding.get("transform") or binding.get("units") or "",
                    "synonyms": " | ".join(spec.get("synonyms") or []),
                }
            )
    return pd.DataFrame(bindings), pd.DataFrame(synonyms), errors


def _local_panel(config, root, bindings, periods):
    import pandas as pd

    jobs = {job["id"]: job for job in config["jobs"]}
    rows = []
    for binding in bindings.to_dict("records"):
        if binding["engine"] != "akshare" or not binding["job_id"]:
            rows.append({**binding, "period": None, "period_sort": None, "value": None, "status": "EXTERNAL"})
            continue
        directory = root / binding["job_id"]
        if not (directory / "current.json").exists():
            rows.append({**binding, "period": None, "period_sort": None, "value": None, "status": "NO_LOCAL"})
            continue
        meta = read_current(directory)
        frame = pd.read_parquet(directory / meta["generation"] / "data.parquet")
        job = jobs[binding["job_id"]]
        date_col = _pick_column(frame.columns, job.get("date_columns"), _DATE_ALIASES)
        value_col = _pick_column(frame.columns, None, _VALUE_ALIASES)
        if not date_col or not value_col:
            rows.append({**binding, "period": None, "period_sort": None, "value": None, "status": "COLUMN_UNMAPPED"})
            continue
        view = frame[[date_col, value_col]].copy()
        forecast_col = _pick_column(frame.columns, None, _FORECAST_ALIASES)
        previous_col = _pick_column(frame.columns, None, _PREVIOUS_ALIASES)
        view["forecast"] = frame[forecast_col] if forecast_col else pd.NA
        view["previous"] = frame[previous_col] if previous_col else pd.NA
        view["period"] = view[date_col].map(
            lambda value, grain=binding["grain"], lag=binding["lag_months"]: format_period(value, grain, lag)
        )
        view = view.dropna(subset=["period"])
        view["period_sort"] = view["period"].map(period_sort_key)
        view = view.sort_values(["period_sort", date_col]).drop_duplicates("period", keep="last")
        view = view.tail(periods)
        if view.empty:
            rows.append({**binding, "period": None, "period_sort": None, "value": None, "status": "EMPTY"})
            continue
        for _, rec in view.iterrows():
            rows.append(
                {
                    **binding,
                    "period": rec["period"],
                    "period_sort": rec["period_sort"],
                    "value": rec[value_col],
                    "forecast": rec["forecast"],
                    "previous": rec["previous"],
                    "status": "OBSERVED",
                }
            )
    return pd.DataFrame(rows)


def run_ssot(config, root, periods=3):
    import pandas as pd

    _assert_period_contract()
    bindings, synonyms, errors = load_ssot(config)
    panel = _local_panel(config, root, bindings, periods)
    dest = root / "_ssot"
    dest.mkdir(parents=True, exist_ok=True)
    bindings.to_parquet(dest / "dictionary.parquet", index=False)
    synonyms.drop_duplicates(["token", "canonical_id"]).to_parquet(dest / "synonyms.parquet", index=False)
    panel.to_parquet(dest / "panel.parquet", index=False)
    observed = panel[panel["status"] == "OBSERVED"] if not panel.empty else panel
    summary = {
        "command": "ssot",
        "canonical": int(bindings["canonical_id"].nunique()) if not bindings.empty else 0,
        "bindings": int(len(bindings)),
        "synonyms": int(synonyms["token"].nunique()) if not synonyms.empty else 0,
        "time_formats": _TIME_FORMAT,
        "observed_rows": int(len(observed)),
        "local_status": dict(Counter(panel["status"])) if not panel.empty else {},
        "errors": errors,
        "path": str(dest),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if not observed.empty:
        matrix = observed.pivot_table(
            index=["canonical_id", "period"],
            columns="engine",
            values="value",
            aggfunc="first",
        ).sort_index()
        print(matrix.round(3).to_string())
    return 2 if errors else 0


# ---------- CLI ----------
def select_jobs(config, args):
    jobs = config["jobs"]
    if args.ids:
        wanted = set(args.ids)
        missing = wanted - {j["id"] for j in jobs}
        if missing:
            raise ValueError("找不到 ID " + ", ".join(sorted(missing)))
        return [j for j in jobs if j["id"] in wanted]
    if args.group:
        rows = [j for j in jobs if j["group"] == args.group]
        if not rows:
            raise ValueError(f"未知群組 {args.group}")
        return rows
    if args.all:
        return jobs
    return [j for j in jobs if j.get("default")]


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    ap.add_argument("--output", type=Path, help="輸出根目錄，預設由參數冊決定")
    sub = ap.add_subparsers(dest="command")
    for cmd in ("plan", "fetch"):
        p = sub.add_parser(
            cmd, help="核對函式與參數" if cmd == "plan" else "依資料集下載及發佈"
        )
        sel = p.add_mutually_exclusive_group()
        sel.add_argument("--id", dest="ids", action="append")
        sel.add_argument("--all", action="store_true")
        sel.add_argument("--group")
        if cmd == "fetch":
            p.add_argument(
                "--force", action="store_true", help="略過 TTL 並由原設定起始日抓取"
            )
    sub.add_parser("ast-map", help="列出引擎模組、定義位置、直接呼叫與 AST 雜湊")
    ssot = sub.add_parser("ssot", help="跨引擎同義字 SSOT，時間格式統一為 YYYY / YYYY-MM / YYYY-MM-DD / nQYY")
    ssot.add_argument("--periods", type=int, default=3)
    sub.add_parser("catalog", help="匯出已安裝 SDK 公開函式的 AST 索引")
    sub.add_parser("probe-plan", help="檢視 ENG110 的候選函式與解析狀態")
    sub.add_parser("vdf-selftest", help="執行原版 MDL011、ENG110 自測（完整 ZIP）")
    for verb in ("vdf-plan", "vdf-fetch"):
        p = sub.add_parser(
            verb, help="使用 GitHub 原引擎規劃或執行深度資料選單（完整 ZIP）"
        )
        p.add_argument("--group")
        p.add_argument("--tier", default="core", choices=("core", "full"))
    args = ap.parse_args(argv if argv is not None else sys.argv[1:] or ["plan"])
    config = validate_config(args.config)
    run = config["runtime"]
    root = (args.output or args.config.resolve().parent / run["output_dir"]).resolve()
    today = datetime.now(ZoneInfo(run["timezone"])).date()
    cmd = args.command
    if cmd is None:
        ap.print_help()
        return 0
    if cmd == "ast-map":
        print(json.dumps(engine_module_map(config), ensure_ascii=False, indent=2))
        return 0
    if cmd == "ssot":
        return run_ssot(config, root, args.periods)
    if cmd.startswith("vdf-"):
        return vdf_dispatch(cmd, args, config, root)
    if cmd == "catalog":
        import pandas as pd

        rows = inventory()
        directory = root / "_catalog"
        with series_lock(directory):
            result = publish(
                pd.DataFrame(rows),
                directory,
                run,
                job={"id": "catalog"},
                fingerprint=digest(rows),
                version=sdk().__version__,
                function="AST",
                asof={},
            )
        print(
            json.dumps(
                {
                    "public_callables": len(rows),
                    "kinds": dict(Counter(r["kind"] for r in rows)),
                    "AST": sum(r["ast_line"] is not None for r in rows),
                    "path": str(directory / result["generation"]),
                },
                ensure_ascii=False,
            )
        )
        return 0
    if cmd == "probe-plan":
        rows = []
        for code, label, candidates in config["vdf_probe_candidates"]:
            for name in candidates:
                rows.append(
                    inspect_job(
                        dict(
                            id=name, function=name, group=code, label=label, kwargs={}
                        ),
                        today,
                    )
                )
    else:
        rows = []
        for job in select_jobs(config, args):
            plan = inspect_job(job, today)
            try:
                row = (
                    run_job(job, plan, run, root, today, args.force)
                    if cmd == "fetch"
                    else plan
                )
            except (
                ValueError,
                RuntimeError,
                PermissionError,
                TimeoutError,
                subprocess.TimeoutExpired,
                sqlite3.Error,
                OSError,
                ImportError,
            ) as exc:
                row = {
                    "id": job["id"],
                    "status": "DENIED"
                    if isinstance(exc, PermissionError)
                    else "FAILED",
                    "reason": str(exc),
                }
            rows.append(row)
            if cmd == "fetch":
                print(json.dumps(row, ensure_ascii=False), file=sys.stderr, flush=True)
    print(
        json.dumps(
            {
                "command": cmd,
                "akshare": sdk().__version__,
                "counts": dict(Counter(r["status"] for r in rows)),
                "jobs": rows,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    if cmd == "fetch" and (
        not rows
        or any(r["status"] not in ("WRITTEN", "CACHED", "UNCHANGED") for r in rows)
    ):
        return 2
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    try:
        if sys.argv[1:] == ["_worker"]:
            worker(json.load(sys.stdin))
        else:
            raise SystemExit(main())
    except (
        ValueError,
        KeyError,
        TypeError,
        ImportError,
        OSError,
        RuntimeError,
        sqlite3.Error,
    ) as error:
        print(f"{type(error).__name__}: {error}", file=sys.stderr)
        raise SystemExit(2)
