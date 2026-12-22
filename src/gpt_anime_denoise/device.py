"""Torch device selection and backend memory helpers."""

from __future__ import annotations

import sys

import torch

GPU_NOTE = ""  # set by default_device() when a visible GPU can't run this torch build


def default_device() -> str:
    """CUDA, else Apple Metal (MPS), else the CPU; --device still overrides.

    is_available() is also true when this torch build has no kernels for the card (a cu130 build on a GTX 10xx), so
    one tiny kernel is run first; when it fails, GPU_NOTE explains and the CPU is used instead of crashing later.
    """
    global GPU_NOTE
    if torch.cuda.is_available():
        try:
            (torch.ones(1, device="cuda") + 1).item()
            return "cuda"
        except Exception:
            GPU_NOTE = (
                f"已安装的 PyTorch 不支持这张显卡（{torch.cuda.get_device_name(0)}），先用 CPU 运行；"
                "要使用显卡请按 docs/user/install.md 的 CUDA 说明换成支持它的 PyTorch 版本。"
            )
            print(GPU_NOTE, file=sys.stderr, flush=True)
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def device_label(device: str) -> str:
    """Human-readable device name; ASCII because it also goes into an HTTP response header."""
    if device == "cuda":
        return str(torch.cuda.get_device_name(0))
    if device == "mps":
        return "Apple GPU (MPS)"
    return "CPU"


def is_oom(err: BaseException) -> bool:
    """CUDA raises its own OutOfMemoryError; MPS raises a RuntimeError that says the same thing."""
    return isinstance(err, torch.cuda.OutOfMemoryError) or "out of memory" in str(err).lower()


def clear_cache(device: str | torch.device) -> None:
    """Release the backend's cached blocks after a big step (a no-op on the CPU)."""
    if str(device).startswith("cuda"):
        torch.cuda.empty_cache()
    elif str(device).startswith("mps"):
        torch.mps.empty_cache()


def free_bytes(device: str | torch.device) -> int:
    """Bytes available to this process on the selected backend (with a CPU RAM fallback)."""
    if str(device).startswith("cuda"):
        return int(torch.cuda.mem_get_info()[0])
    if str(device).startswith("mps"):
        try:
            return int(torch.mps.recommended_max_memory() - torch.mps.driver_allocated_memory())
        except (
            Exception
        ):  # older PyTorch lacks recommended_max_memory: Apple GPUs share system RAM, so use that
            pass
    try:
        import psutil

        return int(psutil.virtual_memory().available)
    except Exception:
        return 4 << 30
