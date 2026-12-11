from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV_DIR = ROOT / ".venv"
VENV_PYTHON = VENV_DIR / "Scripts" / "python.exe"
RELAUNCH_FLAG = "VOICESHIFT_V2_RELAUNCHED"


def _in_project_venv() -> bool:
    try:
        return Path(sys.prefix).resolve() == VENV_DIR.resolve()
    except OSError:
        return False


def _relaunch_in_venv() -> int:
    if not VENV_PYTHON.exists():
        print("VoiceShift: environment belum siap.", file=sys.stderr)
        print(f"  Tidak ditemukan: {VENV_PYTHON}", file=sys.stderr)
        print("  Buat dulu dengan:", file=sys.stderr)
        print("    py -3.11 -m venv .venv", file=sys.stderr)
        print("    .venv\\Scripts\\python.exe -m pip install -r requirements.txt", file=sys.stderr)
        return 1

    if os.environ.get(RELAUNCH_FLAG) == "1":
        print("VoiceShift: gagal masuk ke .venv.", file=sys.stderr)
        print(f"  Interpreter aktif: {sys.executable}", file=sys.stderr)
        print(f"  Target: {VENV_PYTHON}", file=sys.stderr)
        return 1

    env = os.environ.copy()
    env[RELAUNCH_FLAG] = "1"
    try:
        return subprocess.call(
            [str(VENV_PYTHON), str(ROOT / "main.py"), *sys.argv[1:]],
            cwd=str(ROOT),
            env=env,
        )
    except OSError as exc:
        print(f"VoiceShift: tidak bisa menjalankan .venv: {exc}", file=sys.stderr)
        return 1


def main() -> int:
    if not _in_project_venv():
        return _relaunch_in_venv()

    try:
        from app import main as app_main
    except ImportError as exc:
        print(f"VoiceShift: dependency belum lengkap ({exc}).", file=sys.stderr)
        print("  Jalankan: .venv\\Scripts\\python.exe -m pip install -r requirements.txt", file=sys.stderr)
        return 1

    return app_main()


if __name__ == "__main__":
    raise SystemExit(main())
