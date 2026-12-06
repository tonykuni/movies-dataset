#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""Run VCGC diagnostics on the PC, then open the official local Codex agent."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from VIA_TokenStress_v0100 import atomic_json

HERE = Path(__file__).resolve().parent
DEFAULT_REPO = Path.home() / "OneDrive/Documents/movies-dataset"
CODEX_RELEASE = "0.174.0"
INSTALL_SHA256 = "9c7ec5ecb7c90718808d3ab1fc8b285f51f8c28f90c1505aadf333f96645c706"
INSTALLER_FILE = HERE / "codex-install-pinned.ps1"
MAX_INSTALLER_BYTES = 100000
CODEX_BIN = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "Programs/OpenAI/Codex/bin/codex.exe"
TOKEN_SCRIPT = HERE / "VIA_TokenStress_v0100.py"
PROMPT_FILE = HERE / "LOCAL_AGENT_TASK.md"
DEFAULT_WORK = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "VIA/LocalTokenAgent"


def checked_run(command, **options):
    result = subprocess.run([str(item) for item in command], **options)
    if result.returncode:
        raise RuntimeError(f"command failed with exit code {result.returncode}")
    return result


def verified_installer(folder):
    dest = folder / "codex-install.ps1"
    if not INSTALLER_FILE.is_file() or INSTALLER_FILE.stat().st_size > MAX_INSTALLER_BYTES:
        raise ValueError("bundled official installer is missing or oversized")
    raw = INSTALLER_FILE.read_bytes()
    if len(raw) > MAX_INSTALLER_BYTES or hashlib.sha256(raw).hexdigest() != INSTALL_SHA256:
        raise ValueError("official installer SHA-256 mismatch")
    if dest.is_file():
        if hashlib.sha256(dest.read_bytes()).hexdigest() == INSTALL_SHA256:
            return dest
        raise ValueError("existing installer differs from verified source")
    with dest.open("xb") as output:
        output.write(raw)
        output.flush()
        os.fsync(output.fileno())
    return dest


def local_agent(folder):
    candidates = [CODEX_BIN]
    resolved = shutil.which("codex.exe")
    if resolved:
        candidates.insert(0, Path(resolved))
    for candidate in dict.fromkeys(candidates):
        if candidate.is_file():
            measured = checked_run([candidate, "--version"], capture_output=True, text=True)
            sys.stdout.write("已找到 " + measured.stdout.strip() + "\n")
            return candidate
    powershell = shutil.which("pwsh.exe") or shutil.which("powershell.exe")
    if not powershell:
        raise RuntimeError("PowerShell executable is missing")
    script = verified_installer(folder)
    checked_run([powershell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script, "-Release", CODEX_RELEASE])
    if not CODEX_BIN.is_file():
        raise RuntimeError("installer completed but the Codex executable is missing")
    checked_run([CODEX_BIN, "--version"])
    return CODEX_BIN


def accel_env(repo):
    sys.path.insert(0, str(repo / "VeritasIntelligenceAnalytics/supportive modules"))
    try:
        import VIA_SuperAccel_Module as bridge

        result = bridge.activate(apply_limits=True)
        if not result.get("celeritas"):
            raise RuntimeError("accelerator backend missing")
        return {"bridge": bridge.CANONICAL, "thread_budget": result["thread_budget"]}
    finally:
        sys.path.pop(0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=DEFAULT_REPO)
    parser.add_argument("--out", type=Path, default=DEFAULT_WORK)
    args = parser.parse_args()
    if os.name != "nt":
        sys.stderr.write("請在持有 VIA 工作副本的 Windows 電腦執行。\n")
        return 2
    repo = args.repo.resolve()
    if not (repo / "CLAUDE.md").is_file() or not (repo / "AGENTS.md").is_file():
        sys.stderr.write("缺少本機治理檔案，請以 --repo 指定 Git 工作副本。\n")
        return 2
    if not TOKEN_SCRIPT.is_file() or not PROMPT_FILE.is_file():
        sys.stderr.write("請先將整個 ZIP 解壓到同一資料夾。\n")
        return 2
    folder = args.out
    folder.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", VIA_PANORAMA_AUTO="0")
    env.pop("PYTHONHOME", None)
    try:
        accel = accel_env(repo)
        sys.stdout.write("正在本機執行 VCGC 省 Token 壓測，之後啟動本機代理。\n")
        # A failed measurement remains available to the local agent for diagnosis.
        result = subprocess.run([sys.executable, "-X", "utf8", TOKEN_SCRIPT, "--repo", repo,
                                 "--out", folder / "stress"], env=env)
        atomic_json(folder / "preflight.json", {
            "source": "WINDOWS_LOCAL_DISK", "repo": str(repo),
            "python": sys.executable, "stress_rc": result.returncode,
            "bootstrap": str(Path(__file__).resolve()), "accelerator": accel, "official_release_if_installed": CODEX_RELEASE,
        })
        exe = local_agent(folder)
        status = subprocess.run([str(exe), "login", "status"], capture_output=True)
        if status.returncode:
            sys.stdout.write("請在官方登入畫面完成登入；程式會在登入完成後繼續。\n")
            checked_run([exe, "login"])
        task = PROMPT_FILE.read_text(encoding="utf-8")
        task += "\n本次套件目錄：" + str(HERE) + "\n本次本機壓測收據根：" + str(folder) + "\n"
        return subprocess.run([str(exe), "-C", str(repo), "--sandbox", "workspace-write",
                               "--add-dir", str(HERE), "--add-dir", str(folder), task], env=env).returncode
    except (OSError, ValueError, RuntimeError) as error:
        sys.stderr.write(f"本機啟動未完成：{error}\n收據位置：{folder}\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
