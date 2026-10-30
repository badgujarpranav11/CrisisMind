"""CrisisMind all-in-one runner: starts FastAPI backend and Vite frontend together."""

import os
import signal
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND_DIR = ROOT / "backend"
FRONTEND_DIR = ROOT / "frontend"

VENV_PYTHON = BACKEND_DIR / "venv" / "Scripts" / "python.exe"
PYTHON_BIN = str(VENV_PYTHON) if VENV_PYTHON.exists() else sys.executable


def is_service_ready(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=1) as resp:
            return resp.status in (200, 404)
    except Exception:
        return False


def main() -> None:
    print("=" * 60)
    print("           CRISIS MIND - ALL-IN-ONE RUNNER")
    print("=" * 60)
    print(f"[*] Root Directory:      {ROOT}")
    print(f"[*] Python Executable:   {PYTHON_BIN}")
    print()

    # 1. Start Backend
    print("[1/3] Starting FastAPI backend (http://127.0.0.1:8000)...")
    backend_cmd = [
        PYTHON_BIN,
        "-m",
        "uvicorn",
        "main:app",
        "--reload",
        "--host",
        "127.0.0.1",
        "--port",
        "8000",
    ]
    backend_proc = subprocess.Popen(backend_cmd, cwd=str(BACKEND_DIR))

    # 2. Start Frontend
    print("[2/3] Starting Vite frontend (http://localhost:5173)...")
    frontend_cmd = "npm run dev"
    frontend_proc = subprocess.Popen(frontend_cmd, cwd=str(FRONTEND_DIR), shell=True)

    # 3. Wait for both servers to be ready
    print("[3/3] Checking server connectivity...")
    backend_ok = False
    frontend_ok = False

    for attempt in range(1, 25):
        time.sleep(1)
        if not backend_ok and is_service_ready("http://127.0.0.1:8000/"):
            backend_ok = True
            print("  [✓] Backend is UP at http://127.0.0.1:8000")

        if not frontend_ok and is_service_ready("http://localhost:5173/"):
            frontend_ok = True
            print("  [✓] Frontend is UP at http://localhost:5173")

        if backend_ok and frontend_ok:
            break

    print()
    print("=" * 60)
    print("  CrisisMind is ONLINE and running!")
    print("  - Frontend App:   http://localhost:5173")
    print("  - Backend API:    http://127.0.0.1:8000")
    print("  - API Swagger UI: http://127.0.0.1:8000/docs")
    print("=" * 60)
    print("Opening browser now...")
    webbrowser.open("http://localhost:5173")
    print("\nPress Ctrl+C in this window at any time to stop both servers.\n")

    try:
        while True:
            # Check if any process died unexpectedly
            if backend_proc.poll() is not None:
                print(f"[!] Backend process exited with code {backend_proc.returncode}")
                break
            if frontend_proc.poll() is not None:
                print(f"[!] Frontend process exited with code {frontend_proc.returncode}")
                break
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[*] Stopping all CrisisMind servers...")
    finally:
        # Gracefully terminate child processes
        try:
            backend_proc.terminate()
            backend_proc.wait(timeout=3)
        except Exception:
            backend_proc.kill()

        try:
            frontend_proc.terminate()
            frontend_proc.wait(timeout=3)
        except Exception:
            frontend_proc.kill()

        print("[✓] All servers stopped successfully.")


if __name__ == "__main__":
    main()

