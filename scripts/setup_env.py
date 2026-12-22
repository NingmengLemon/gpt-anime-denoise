# /// script
# requires-python = "==3.12.*"
# dependencies = []
# ///
"""Prepare the uv-managed environment for gpt-anime-denoise.

Run with ``uv run scripts/setup_env.py`` (or ``python scripts/setup_env.py``).
uv must already be installed; this script runs ``uv sync`` from the project root
and then checks that torch and the other runtime dependencies can be imported.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CHECK = r"""
import json
import numpy
import PIL
import spandrel
import streamlit
import torch

ok = torch.cuda.is_available()
gpu = None
cap = None
kernel = None
if ok:
    gpu = torch.cuda.get_device_name(0)
    cap = "%d.%d" % torch.cuda.get_device_capability(0)
    try:
        kernel = (torch.ones(1, device="cuda") + 1).item() == 2
    except Exception:
        kernel = False
mps = bool(getattr(torch.backends, "mps", None) and torch.backends.mps.is_available())
print("CHECK" + json.dumps({
    "torch": torch.__version__,
    "cuda": torch.version.cuda,
    "hip": getattr(torch.version, "hip", None),
    "mps": mps,
    "gpu": gpu,
    "cap": cap,
    "kernel": kernel,
}))
"""


def capture(cmd: list[str], timeout: float = 60) -> tuple[int, str, str]:
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
        )
    except (OSError, subprocess.SubprocessError) as error:
        return 1, "", str(error)
    return result.returncode, result.stdout, result.stderr


def gpu_names() -> list[str]:
    if sys.platform == "darwin":
        output = capture(["system_profiler", "SPDisplaysDataType"])[1]
        found = [
            line.split(":", 1)[1].strip()
            for line in output.splitlines()
            if line.strip().startswith(("Chipset Model", "Chip:"))
        ]
        return [name for name in found if name][:4]
    if os.name == "nt":
        output = capture(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "(Get-CimInstance Win32_VideoController).Name",
            ]
        )[1]
    elif shutil.which("lspci"):
        output = "\n".join(
            line.split(": ", 1)[-1]
            for line in capture(["lspci"])[1].splitlines()
            if "VGA" in line or "3D" in line
        )
    else:
        output = ""
    return [line.strip() for line in output.splitlines() if line.strip()]


def platform_plan() -> tuple[bool, str]:
    """Return (supported, human-readable plan) for the current machine."""
    machine = platform.machine().lower()
    if sys.platform == "darwin":
        if machine == "arm64":
            return True, "Apple Silicon macOS：PyPI 上的 PyTorch wheel（自带 Metal / MPS）"
        return False, "Intel Mac 不在支持范围内：新版 PyTorch 没有 x86_64 macOS wheel"
    if os.name == "nt":
        if machine in ("amd64", "x86_64"):
            return True, "Windows x86-64：cuda 13 版 PyTorch（pytorch_cu130）"
        return False, f"Windows {machine} 不在支持范围内"
    if sys.platform.startswith("linux"):
        if machine in ("x86_64", "amd64"):
            return True, "Linux x86-64：cuda 13 版 PyTorch（pytorch_cu130）"
        return False, f"Linux {machine} 不在支持范围内"
    return False, f"{sys.platform} 不在支持范围内"


def verify(uv: str) -> int:
    code, stdout, stderr = capture(
        [uv, "run", "--project", str(ROOT), "--no-sync", "python", "-c", CHECK],
        timeout=300,
    )
    line = next((item for item in stdout.splitlines() if item.startswith("CHECK")), None)
    if code != 0 or line is None:
        print("环境检查失败（uv 或依赖导入失败）：", file=sys.stderr)
        if stderr.strip():
            print(stderr.rstrip()[-3000:], file=sys.stderr)
        return 1
    result = json.loads(line[5:])
    backend = (
        f"ROCm {result['hip']}"
        if result.get("hip")
        else f"CUDA {result['cuda']}"
        if result.get("cuda")
        else "Metal / MPS"
        if result.get("mps")
        else "CPU"
    )
    print(
        f"\n完成：torch {result['torch']} · {backend} · "
        + (f"显卡 {result['gpu']}" if result.get("gpu") else "使用 CPU")
    )
    if result.get("gpu") and result.get("kernel") is False:
        print(
            f"警告：这张显卡（计算能力 {result.get('cap')}）跑不了当前 PyTorch 构建，"
            "运行时会退回 CPU。可以按 docs/user/install.md 的 CUDA 说明换一个索引。"
        )
    elif not result.get("gpu") and not result.get("mps"):
        print("提示：没有检测到可用的 CUDA / MPS，先用 CPU 运行；NVIDIA 用户请检查驱动。")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dev", action="store_true", help="同时安装 dev 依赖组")
    parser.add_argument("--no-check", action="store_true", help="同步后不检查依赖与显卡")
    parser.add_argument("--yes", action="store_true", help="不询问确认直接安装")
    args = parser.parse_args()

    uv = shutil.which("uv")
    if uv is None:
        raise SystemExit("找不到 uv。请先安装 uv：https://docs.astral.sh/uv/")
    # When launched through `uv run <script>`, uv points VIRTUAL_ENV at the script's own environment.
    # Drop it so nested `uv` calls target the project environment selected by --project.
    os.environ.pop("VIRTUAL_ENV", None)

    supported, plan = platform_plan()
    names = gpu_names()
    print("gpt-anime-denoise 环境准备\n")
    print(f"平台：{plan}")
    print("显卡：" + ("、".join(names) if names else "没有识别到"))
    if not supported:
        raise SystemExit(1)

    sync = [uv, "sync", "--project", str(ROOT), "--locked"]
    if not args.dev:
        sync.append("--no-dev")
    print("将运行：" + " ".join(sync), flush=True)
    if not args.yes:
        try:
            if input("按回车开始安装，输入 n 取消：").strip().lower() in ("n", "no"):
                raise SystemExit("已取消。")
        except EOFError:
            raise SystemExit("没有收到确认。加 --yes 可以跳过询问。") from None

    print()
    try:
        result = subprocess.run(sync, check=False, timeout=3600)
    except subprocess.TimeoutExpired:
        raise SystemExit("uv sync 超时（超过 1 小时），请检查网络或镜像后重试。") from None
    if result.returncode != 0:
        raise SystemExit("uv sync 失败，见上面的信息。")
    if not args.no_check:
        raise SystemExit(verify(uv))
    print("\n环境已同步。")


if __name__ == "__main__":
    main()
