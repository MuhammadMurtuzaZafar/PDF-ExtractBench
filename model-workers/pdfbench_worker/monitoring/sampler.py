"""Measures a process and everything it starts, from the outside."""

import time

import psutil

from pdfbench_worker.monitoring.hardware import gpu_handles, nvml

MAX_SAMPLES = 240
MB = 1024 * 1024


class Sampler:
    def __init__(self, pid: int):
        self.root = psutil.Process(pid)
        self.start = time.perf_counter()
        self.peak_ram = 0.0
        self.cpu_by_process: dict[tuple, float] = {}  # (pid, creation time) -> CPU seconds
        self.samples: list[dict] = []
        self.gpu_load: list[float] = []
        self.peak_vram_process: float | None = None
        self.peak_vram_device: float | None = None
        self.handles = gpu_handles()
        self.vram_before = self._device_vram()
        self._last = (self.start, 0.0)

    def _device_vram(self) -> float:
        return sum(nvml().nvmlDeviceGetMemoryInfo(h).used for h in self.handles) / MB

    def sample(self) -> float:
        """Take one measurement. Returns the memory in use now, in MB."""
        ram, pids = 0, set()
        try:
            tree = [self.root, *self.root.children(recursive=True)]
        except psutil.Error:
            tree = []
        for process in tree:
            try:
                with process.oneshot():
                    ram += process.memory_info().rss
                    times = process.cpu_times()
                    key = process.pid, process.create_time()
                self.cpu_by_process[key] = times.user + times.system
                pids.add(process.pid)
            except psutil.Error:
                continue
        now, cpu = time.perf_counter(), sum(self.cpu_by_process.values())
        elapsed = max(now - self._last[0], 1e-6)
        entry = {
            "t": round(now - self.start, 2),
            "ram_mb": round(ram / MB, 1),
            "cpu_percent": round(100 * max(cpu - self._last[1], 0) / elapsed, 1),
        }
        self._last = now, cpu
        self.peak_ram = max(self.peak_ram, ram / MB)
        if self.handles:
            self._sample_gpu(entry, pids)
        if tree:
            self.samples.append(entry)
            if len(self.samples) > MAX_SAMPLES * 2:
                self.samples = self.samples[::2]
        return ram / MB

    def _sample_gpu(self, entry: dict, pids: set[int]) -> None:
        lib, mine = nvml(), 0
        load = max(lib.nvmlDeviceGetUtilizationRates(h).gpu for h in self.handles)
        for handle in self.handles:
            for process in lib.nvmlDeviceGetComputeRunningProcesses(handle):
                if process.pid in pids and process.usedGpuMemory:
                    mine += process.usedGpuMemory
        if mine:
            self.peak_vram_process = max(self.peak_vram_process or 0, mine / MB)
        grown = max(self._device_vram() - self.vram_before, 0)
        self.peak_vram_device = max(self.peak_vram_device or 0, grown)
        self.gpu_load.append(load)
        entry |= {"gpu_percent": load, "vram_mb": round(mine / MB if mine else grown, 1)}

    def other_cpu_seconds(self) -> float:
        """CPU time of child processes, as last seen while they were alive."""
        return sum(v for (pid, _), v in self.cpu_by_process.items() if pid != self.root.pid)

    def gpu_summary(self) -> dict:
        if not self.handles:
            return {"gpu_percent": None, "peak_vram_mb": None, "vram_source": None}
        exact = self.peak_vram_process is not None
        # Inside containers NVML often cannot match processes, so fall back to the device's growth.
        vram = self.peak_vram_process if exact else self.peak_vram_device
        return {
            "gpu_percent": round(sum(self.gpu_load) / max(len(self.gpu_load), 1), 1),
            "peak_vram_mb": round(vram or 0, 1),
            "vram_source": "process" if exact else "device",
        }
