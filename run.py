"""Start Kitne Log? on this computer. No AWS account needed.

  python run.py            set up, then open the app
  python run.py --score    set up, then score the agent on the 100 test replies
  python run.py --model X  use another Ollama model

Needs Python 3.10 or newer and Ollama (https://ollama.com/download).
"""
import argparse
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import venv
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OLLAMA = os.environ.get("OLLAMA_HOST_URL", "http://127.0.0.1:11434")
NEEDS = ["-r", str(ROOT / "backend/requirements.txt"), "moto[dynamodb]>=5", "ollama>=0.5,<1"]


def python() -> str:
    """A private environment, made once, so nothing else on the computer changes."""
    home = ROOT / ".venv"
    exe = home / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not (home / "ready").exists():
        print("Installing what the app needs (first run only)...", flush=True)
        venv.create(home, with_pip=True, clear=True)
        subprocess.run([str(exe), "-m", "pip", "install", "-q", *NEEDS], check=True)
        (home / "ready").touch()
    return str(exe)


def ensure_model(name: str) -> None:
    try:
        with urllib.request.urlopen(f"{OLLAMA}/api/tags", timeout=5) as r:
            have = [m["name"] for m in json.load(r)["models"]]
    except (urllib.error.URLError, OSError):
        sys.exit("Ollama is not running. Install it from https://ollama.com/download, open it, then run this again.")
    if name in have or f"{name}:latest" in have:
        return
    print(f"Downloading {name} (first run only, several GB)...", flush=True)
    req = urllib.request.Request(f"{OLLAMA}/api/pull", json.dumps({"model": name}).encode(),
                                 {"content-type": "application/json"})
    with urllib.request.urlopen(req) as r:
        for line in r:
            d = json.loads(line)
            if "error" in d:
                sys.exit(f"Ollama could not download {name}: {d['error']}")
            if d.get("total"):
                print(f"\r  {100 * d.get('completed', 0) // d['total']}% of {d['total'] / 1e9:.1f} GB   ", end="", flush=True)
    print()


def main() -> None:
    if sys.version_info < (3, 10):
        sys.exit(f"This needs Python 3.10 or newer. You have {sys.version.split()[0]}.")
    p = argparse.ArgumentParser()
    p.add_argument("--score", action="store_true")
    p.add_argument("--model", default="gemma4:e4b")
    p.add_argument("--port", type=int, default=8000)
    a = p.parse_args()
    exe = python()
    ensure_model(a.model)
    env = {**os.environ, "READER": "local", "MODEL_ID": a.model, "PORT": str(a.port), "PYTHONUTF8": "1"}
    if a.score:
        sys.exit(subprocess.run([exe, str(ROOT / "eval/run.py"), "--reader", "local", "--model", a.model, "--misses"],
                                env=env).returncode)
    threading.Thread(target=lambda: (time.sleep(6), webbrowser.open(f"http://localhost:{a.port}")), daemon=True).start()
    try:
        subprocess.run([exe, str(ROOT / "scripts/local.py")], env=env)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
