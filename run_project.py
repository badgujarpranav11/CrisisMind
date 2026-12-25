import os
import sys
import time
import socket
import subprocess
import webbrowser

def is_port_in_use(port, host='127.0.0.1'):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0

def wait_for_port(port, host='127.0.0.1', timeout=20):
    start = time.time()
    while time.time() - start < timeout:
        if is_port_in_use(port, host):
            return True
        time.sleep(0.5)
    return False

def main():
    root_dir = os.path.dirname(os.path.abspath(__file__))
    frontend_dir = os.path.join(root_dir, "frontend")

    print("=" * 65)
    print("       CRISISMIND 3.0 — UNIFIED RUNNER SERVICE        ")
    print("=" * 65)

    # Detect python executable (prefer venv if available)
    venv_python = os.path.join(root_dir, "backend", "venv", "Scripts", "python.exe")
    python_exe = venv_python if os.path.exists(venv_python) else sys.executable
    print(f"Using Python: {python_exe}")

    # 1. Start FastAPI Backend
    print("\n[1/2] Starting FastAPI Backend on http://127.0.0.1:8000 ...")
    backend_cmd = [
        python_exe, "-m", "uvicorn", "main:app",
        "--host", "127.0.0.1", "--port", "8000",
        "--app-dir", "backend", "--reload"
    ]
    backend_proc = subprocess.Popen(
        backend_cmd,
        cwd=root_dir,
        creationflags=subprocess.CREATE_NEW_CONSOLE if os.name == 'nt' else 0
    )

    # 2. Start Vite Frontend
    print("[2/2] Starting React/Vite Frontend on http://127.0.0.1:5173 ...")
    npm_exe = "npm.cmd" if os.name == 'nt' else "npm"
    frontend_cmd = [npm_exe, "run", "dev"]
    frontend_proc = subprocess.Popen(
        frontend_cmd,
        cwd=frontend_dir,
        creationflags=subprocess.CREATE_NEW_CONSOLE if os.name == 'nt' else 0
    )

    print("\nWaiting for services to initialize...")
    backend_ready = wait_for_port(8000, timeout=15)
    frontend_ready = wait_for_port(5173, timeout=15)

    if backend_ready:
        print("  [OK] Backend active at http://127.0.0.1:8000/docs")
    else:
        print("  [WAIT] Backend is initializing...")

    if frontend_ready:
        print("  [OK] Frontend active at http://127.0.0.1:5173/")
    else:
        print("  [WAIT] Frontend is initializing...")

    print("\n" + "=" * 65)
    print("  APPLICATION IS LIVE!")
    print("  Direct Link: http://localhost:5173/citizen")
    print("  (Both services running in dedicated console windows)")
    print("=" * 65 + "\n")

    try:
        webbrowser.open("http://localhost:5173/citizen")
    except Exception:
        pass

    try:
        # Keep runner alive while processes run
        while True:
            time.sleep(2)
    except KeyboardInterrupt:
        print("\nStopping services...")
        try:
            backend_proc.terminate()
            frontend_proc.terminate()
        except Exception:
            pass
        print("Done.")

if __name__ == "__main__":
    main()
