import os
import platform
from typing import Any

import psutil
import torch

DTYPES = ("float32", "float16", "bfloat16")


def memory(device: str) -> dict[str, int]:
    m = {
        "rss": psutil.Process().memory_info().rss,
        "available": psutil.virtual_memory().available,
    }
    try:
        m["swap_used"] = psutil.swap_memory().used
    except OSError:
        pass
    if device == "mps":
        m.update(
            mps_allocated=torch.mps.current_allocated_memory(),
            mps_driver=torch.mps.driver_allocated_memory(),
        )
    return m


def guard(device: str, baseline: int | None = None) -> int | None:
    reading = memory(device)
    swap = reading.get("swap_used")
    if baseline is not None and swap is not None and swap - baseline > 512 * 1024**2:
        raise MemoryError("System swap grew by over 512 MiB. Stop this run.")
    if reading["available"] < 512 * 1024**2:
        raise MemoryError("Available RAM below 512 MiB. Stop and free memory.")

    return swap


def sync(device: str) -> None:
    if device == "mps":
        torch.mps.synchronize()
    if device == "cuda":
        torch.cuda.synchronize()


def devices() -> dict[str, bool]:
    return {
        "cpu": True,
        "cuda": torch.cuda.is_available(),
        "mps": torch.backends.mps.is_available(),
    }


def probe(device: str, dtype: str) -> None:
    if dtype not in DTYPES or not devices().get(device):
        raise ValueError(f"Unavailable {device}/{dtype}, detected {devices()}")
    if device == "mps" and os.getenv("PYTORCH_ENABLE_MPS_FALLBACK") == "1":
        raise ValueError("Disable MPS fallback before benchmarking")
    x = torch.tensor(
        [[1.0, 2.0], [3.0, 4.0]], device=device, dtype=getattr(torch, dtype)
    )
    y = x @ x
    z = y.softmax(-1)
    sync(device)
    expected = torch.tensor([[7.0, 10.0], [15.0, 22.0]])
    torch.testing.assert_close(y.float().cpu(), expected)
    torch.testing.assert_close(
        z.float().cpu(), expected.softmax(-1), atol=0.005, rtol=0.005
    )


def select(device: str = "auto", dtype: str = "auto") -> tuple[str, str]:
    if device == "auto":
        device = next(k for k in ("cuda", "mps", "cpu") if devices()[k])
    if dtype == "auto":
        dtype = "float16"
    probe(device, dtype)
    return device, dtype


def inspect() -> dict[str, Any]:
    results = {}
    for d, available in devices().items():
        if available:
            for t in DTYPES:
                try:
                    probe(d, t)
                    results[f"{d}/{t}"] = "pass"
                except Exception as exc:
                    results[f"{d}/{t}"] = str(exc)
    return dict(
        os=platform.platform(),
        python=platform.python_version(),
        torch=torch.__version__,
        devices=devices(),
        mps_built=torch.backends.mps.is_built(),
        probes=results,
        ram=psutil.virtual_memory().total,
        initial=memory("cpu"),
    )
