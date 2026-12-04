"""CrisisMind 3.0 - Unified Concurrent Platform Runner.

Starts FastAPI Backend (port 8000) and Vite React Frontend (port 5173) concurrently
in a single terminal with real-time merged logging and automated browser launch.
"""

import os
import sys
import time
import socket
import threading
import subprocess
import webbrowser
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"

# Prefer virtualenv python if present, else active python
VENV_PYTHON = BACKEND_DIR / "venv" / "Scripts" / "python.exe"
PYTHON_BIN = str(VENV_PYTHON) if VENV_PYTHON.exists() else sys.executable


def is_port_listening(port: int, host: str = "127.0.0.1") -> bool:
    """Check if TCP port is accepting connections."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.5)
            return sock.connect_ex((host, port)) == 0
    except Exception:
        return False


def wait_for_services(timeout_seconds: int = 25) -> tuple[bool, bool]:
    """Wait for ports 8000 and 5173 to become active."""
    start = time.time()
    backend_up = False
    frontend_up = False

    while time.time() - start < timeout_seconds:
        if not backend_up and is_port_listening(8000):
            backend_up = True
            print("  [✓] Backend is UP and listening on http://127.0.0.1:8000")

        if not frontend_up and is_port_listening(5173):
            frontend_up = True
            print("  [✓] Frontend is UP and listening on http://localhost:5173")

        if backend_up and frontend_up:
            return True, True

        time.sleep(0.5)

    return backend_up, frontend_up


def stream_pipe(pipe, prefix):
    """Forward subprocess stdout/stderr line-by-line with a formatted prefix."""
    try:
        for line in iter(pipe.readline, ""):
            if not line:
                break
            stripped = line.rstrip()
            if stripped:
                print(f"[{prefix}] {stripped}", flush=True)
    except Exception:
        pass
    finally:
        try:
            pipe.close()
        except Exception:
            pass


def main():
    print("=" * 65)
    print("       CRISISMIND 3.0 — UNIFIED CONCURRENT PLATFORM RUNNER     ")
    print("=" * 65)
    print(f"[*] Workspace Root: {ROOT_DIR}")
    print(f"[*] Python Runtime: {PYTHON_BIN}")
    print()

    # 1. Spawn Backend Process
    print("[1/2] Initializing FastAPI Backend (Uvicorn)...")
    backend_cmd = [
        PYTHON_BIN,
        "-m",
        "uvicorn",
        "main:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8000",
        "--app-dir",
        "backend",
        "--reload",
    ]
    backend_proc = subprocess.Popen(
        backend_cmd,
        cwd=str(ROOT_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )

    # 2. Spawn Frontend Process
    print("[2/2] Initializing Vite React Frontend...")
    npm_cmd = "npm run dev -- --host 127.0.0.1 --port 5173"
    frontend_proc = subprocess.Popen(
        npm_cmd,
        cwd=str(FRONTEND_DIR),
        shell=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )

    # Start asynchronous log forwarding threads
    t_backend = threading.Thread(
        target=stream_pipe,
        args=(backend_proc.stdout, "BACKEND"),
        daemon=True,
    )
    t_frontend = threading.Thread(
        target=stream_pipe,
        args=(frontend_proc.stdout, "FRONTEND"),
        daemon=True,
    )
    t_backend.start()
    t_frontend.start()

    print("\nWaiting for network ports (8000 & 5173) to bind...")
    b_ok, f_ok = wait_for_services(timeout_seconds=20)

    print()
    print("=" * 65)
    if b_ok and f_ok:
        print("  ALL SERVICES ARE RUNNING SUCCESSFULLY!")
        print("  - Citizen Emergency Portal : http://localhost:5173/citizen")
        print("  - Tactical Command Center  : http://localhost:5173/dashboard")
        print("  - Backend Swagger API Docs : http://127.0.0.1:8000/docs")
        print("=" * 65)
        print("Opening Google Chrome to Citizen Portal...")
        try:
            webbrowser.open("http://localhost:5173/citizen")
        except Exception:
            pass
    else:
        print("  [WARNING] One or more ports did not respond within timeout:")
        print(f"  - Port 8000 (Backend):  {'READY' if b_ok else 'PENDING/FAILED'}")
        print(f"  - Port 5173 (Frontend): {'READY' if f_ok else 'PENDING/FAILED'}")
        print("=" * 65)

    print("\n[Press Ctrl+C at any time in this window to stop both servers]\n")

    try:
        while True:
            # Monitor process life
            b_ret = backend_proc.poll()
            f_ret = frontend_proc.poll()

            if b_ret is not None:
                print(f"\n[CRISIS ALERT] Backend exited with code {b_ret}!")
                break
            if f_ret is not None:
                print(f"\n[CRISIS ALERT] Frontend exited with code {f_ret}!")
                break

            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopping CrisisMind services...")
    finally:
        print("Shutting down processes...")
        try:
            backend_proc.terminate()
            frontend_proc.terminate()
            backend_proc.wait(timeout=2)
            frontend_proc.wait(timeout=2)
        except Exception:
            try:
                backend_proc.kill()
                frontend_proc.kill()
            except Exception:
                pass
        print("Both servers have stopped cleanly.")


if __name__ == "__main__":
    main()

