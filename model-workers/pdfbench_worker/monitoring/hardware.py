import logging
import os
import platform
import re
from functools import lru_cache
from pathlib import Path

import psutil

from app.config import get_settings

log = logging.getLogger("pdfbench.worker")


@lru_cache
def nvml():
    """The NVML module when an NVIDIA GPU is usable, otherwise None."""
    try:
        import pynvml

        pynvml.nvmlInit()
        return pynvml if pynvml.nvmlDeviceGetCount() else None
    except Exception:
        return None


def gpu_handles() -> list:
    lib = nvml()
    if not lib:
        return []
    return [lib.nvmlDeviceGetHandleByIndex(i) for i in range(lib.nvmlDeviceGetCount())]


def device() -> str:
    wanted = get_settings().benchmark_device
    if wanted == "auto":
        return "gpu" if nvml() else "cpu"
    if wanted == "gpu" and not nvml():
        raise RuntimeError("BENCHMARK_DEVICE=gpu, but no NVIDIA GPU is visible to this worker")
    return wanted


def _cpu_name() -> str:
    try:
        found = re.search(r"model name\s*:\s*(.+)", Path("/proc/cpuinfo").read_text())
        if found:
            return found[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def _container_limits() -> tuple[float | None, float | None]:
    """(CPU cores, RAM in GB) allowed by cgroup v2, when limited."""
    cores = ram = None
    try:
        quota, period = Path("/sys/fs/cgroup/cpu.max").read_text().split()
        cores = None if quota == "max" else int(quota) / int(period)
        limit = Path("/sys/fs/cgroup/memory.max").read_text().strip()
        ram = None if limit == "max" else int(limit) / 1024**3
    except (OSError, ValueError):
        pass
    return cores, ram


@lru_cache
def describe() -> dict:
    cores, ram = _container_limits()
    try:
        usable = len(os.sched_getaffinity(0))
    except AttributeError:
        usable = psutil.cpu_count() or 1
    gpus = []
    for handle in gpu_handles():
        name = nvml().nvmlDeviceGetName(handle)
        memory = nvml().nvmlDeviceGetMemoryInfo(handle).total
        gpus.append({"name": name, "vram_gb": round(memory / 1024**3, 1)})
    return {
        "cpu": _cpu_name(),
        "cores": round(min(cores or usable, usable), 1),
        "ram_gb": round(min(ram or 1e9, psutil.virtual_memory().total / 1024**3), 1),
        "gpus": gpus,
        "device": device(),
        "os": f"{platform.system()} {platform.machine()}",
    }


def label(hardware: dict) -> str:
    """A short name for grouping results by machine."""
    text = f"{hardware['cpu']}, {hardware['cores']:g} cores, {hardware['ram_gb']:.0f} GB"
    if hardware["device"] == "gpu" and hardware["gpus"]:
        text += f", {hardware['gpus'][0]['name']}"
    return text[:200]
