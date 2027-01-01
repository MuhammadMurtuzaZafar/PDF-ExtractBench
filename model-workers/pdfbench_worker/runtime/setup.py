"""Installs model environments and downloads their weights.

    python -m pdfbench_worker.runtime.setup light rapidocr docling
    python -m pdfbench_worker.runtime.setup --weights-only docling
    python -m pdfbench_worker.runtime.setup --install-only light

Each name is a model family or a single model. A name that is both means the single model.
"""

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from app.config import REPO_ROOT, get_settings
from app.logs import setup_logging
from app.services.catalog import load_catalog
from pdfbench_worker.adapters import ADAPTERS
from pdfbench_worker.benchmark.runner import run_model
from pdfbench_worker.monitoring.hardware import device

REQUIREMENTS = Path(__file__).resolve().parents[2] / "requirements"
SAMPLE = REPO_ROOT / "examples" / "sample.pdf"


def install(env: str) -> None:
    target = get_settings().model_envs_dir.absolute() / env
    uv = shutil.which("uv") or str(Path(sys.executable).with_name("uv"))
    if not (target / "pyvenv.cfg").exists():
        subprocess.run([uv, "venv", "--python", sys.executable, str(target)], check=True)
    python = target / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    packages = str(REQUIREMENTS / f"{env}.txt")
    subprocess.run([uv, "pip", "install", "--python", str(python), "-r", packages], check=True)


def download(model: dict) -> bool:
    """Weights arrive by running the model once with network access, in each mode that may load
    different files. The model counts as ready only when all of these runs worked."""
    adapter = ADAPTERS[model["id"]](get_settings().model_cache_dir.resolve())
    if not adapter.needs_weights:
        return True
    if not model["cpu"] and device() == "cpu":
        print(f"{model['name']}: skipped, it needs an NVIDIA GPU")
        return True
    for mode in [m for m in ("ocr", "tables", "structured") if m in model["modes"]]:
        with tempfile.TemporaryDirectory(prefix="pdfbench-") as folder:
            print(f"{model['name']}: preparing {mode} ...", flush=True)
            options = {"dpi": 150, "image_format": "png"}
            outcome = run_model(
                model["id"], SAMPLE, [1, 2], mode, options, device(), Path(folder) / "run",
                lambda *_: None, lambda: False, online=True,
            )
        if outcome.status != "completed":
            print(f"{model['name']}: {outcome.error}", file=sys.stderr)
            return False
    adapter.ready_marker.parent.mkdir(parents=True, exist_ok=True)
    adapter.ready_marker.touch()
    print(f"{model['name']}: ready")
    return True


def main() -> None:
    models = load_catalog()["models"]
    names = list(dict.fromkeys([m["env"] for m in models] + [m["id"] for m in models]))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="+", choices=names, metavar="name")
    only = parser.add_mutually_exclusive_group()
    only.add_argument("--install-only", action="store_true")
    only.add_argument("--weights-only", action="store_true")
    args = parser.parse_args()
    setup_logging()
    get_settings().model_timeout_seconds = max(get_settings().model_timeout_seconds, 3600)
    good = True
    for name in args.names:
        chosen = [m for m in models if m["id"] == name] or [m for m in models if m["env"] == name]
        if not args.weights_only:
            install(chosen[0]["env"])
        if not args.install_only:
            good = all([download(m) for m in chosen]) and good
    sys.exit(0 if good else 1)


if __name__ == "__main__":
    main()
