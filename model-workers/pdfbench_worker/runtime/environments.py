"""Finds each model family's Python and builds the clean environment a model process gets."""

import json
import logging
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from app.config import get_settings
from app.services.catalog import load_catalog, models_by_id

log = logging.getLogger("pdfbench.worker")
PACKAGE_ROOT = Path(__file__).resolve().parents[2]
# Only these reach a model process. Database, queue and storage credentials never do.
PASSED = (
    "PATH", "LANG", "LC_ALL", "TZ", "LD_LIBRARY_PATH", "CUDA_VISIBLE_DEVICES",
    "NVIDIA_VISIBLE_DEVICES", "NVIDIA_DRIVER_CAPABILITIES", "TESSDATA_PREFIX",
)
PASSED_ONLINE = (
    "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "no_proxy",
    "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE", "HF_TOKEN", "HF_ENDPOINT",
    "PADDLE_PDX_MODEL_SOURCE",
)


def python_for(env: str) -> str:
    folder = "Scripts/python.exe" if os.name == "nt" else "bin/python"
    path = get_settings().model_envs_dir.absolute() / env / folder
    return str(path) if path.exists() else sys.executable


def model_env(device: str, home: Path, online: bool = False) -> dict[str, str]:
    settings = get_settings()
    cache = settings.model_cache_dir.resolve()
    cache.mkdir(parents=True, exist_ok=True)
    names = PASSED + (PASSED_ONLINE if online else ())
    env = {k: v for k, v in os.environ.items() if k in names}
    env |= {
        "PYTHONPATH": str(PACKAGE_ROOT),
        "PYTHONUNBUFFERED": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "HOME": str(home),
        "TMPDIR": str(home),
        "XDG_CACHE_HOME": str(cache),
        "HF_HOME": str(cache / "huggingface"),
        "TORCH_HOME": str(cache / "torch"),
        "PADDLE_PDX_CACHE_HOME": str(cache / "paddlex"),
        "HF_HUB_DISABLE_TELEMETRY": "1",
        "HF_HUB_DISABLE_XET": "1",  # plain HTTPS downloads pass through more firewalls
        "DO_NOT_TRACK": "1",
        "TOKENIZERS_PARALLELISM": "false",
    }
    if not online:
        # A download in the middle of a benchmark would be timed as model work.
        env |= {
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK": "True",
        }
    if device == "cpu":
        env["CUDA_VISIBLE_DEVICES"] = ""
    if settings.model_cpu_threads:
        threads = str(settings.model_cpu_threads)
        env |= {"OMP_NUM_THREADS": threads, "MKL_NUM_THREADS": threads, "OMP_THREAD_LIMIT": threads}
    return env


def check_models(device: str) -> dict[str, dict]:
    """Ask every environment which of its models can run right now."""
    settings = get_settings()
    by_env: dict[str, list[str]] = {}
    for model in load_catalog()["models"]:
        by_env.setdefault(model["env"], []).append(model["id"])
    states: dict[str, dict] = {}
    for env, ids in by_env.items():
        command = [python_for(env), "-m", "pdfbench_worker.runtime.child", "--check"]
        command += [str(settings.model_cache_dir.resolve()), *ids]
        try:
            done = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=120,
                env=model_env(device, Path(tempfile.gettempdir())),
            )
            states |= json.loads(done.stdout.strip().splitlines()[-1])
        except (subprocess.TimeoutExpired, OSError, IndexError, ValueError):
            log.exception("model check failed", extra={"environment": env})
            broken = {"ok": False, "reason": "Broken installation", "version": None}
            states |= {model_id: broken for model_id in ids}
    if device == "cpu":
        for model_id, state in states.items():
            if state["ok"] and not models_by_id()[model_id]["cpu"]:
                states[model_id] = {"ok": False, "reason": "Needs an NVIDIA GPU", "version": None}
    return states
