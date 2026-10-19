import sys
import os
import time
import subprocess
import webbrowser
import requests

# Ensure proper Unicode/emoji handling on Windows consoles
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

def get_python_executable(base_dir):
    """
    Finds the best Python interpreter with all required backend libraries installed.
    Tests importing backend libraries to ensure it is not blocked by Windows Smart App Control.
    """
    candidates = []

    # 1. Check Anaconda / Conda
    user_home = os.path.expanduser("~")
    for conda_p in [
        os.path.join(user_home, "anaconda3", "python.exe"),
        r"C:\Users\zscab\anaconda3\python.exe",
        os.path.join(user_home, "miniconda3", "python.exe"),
    ]:
        if os.path.isfile(conda_p) and conda_p not in candidates:
            candidates.append(conda_p)

    # 2. Check Virtual Environments
    for venv_sub in ["venv", ".venv"]:
        v_py = os.path.join(base_dir, venv_sub, "Scripts", "python.exe") if sys.platform == "win32" else os.path.join(base_dir, venv_sub, "bin", "python")
        if os.path.isfile(v_py) and v_py not in candidates:
            candidates.append(v_py)

    # 3. Current running interpreter
    if sys.executable not in candidates:
        candidates.append(sys.executable)

    for py in candidates:
        try:
            res = subprocess.run(
                [py, "-c", "import numpy.random, fastapi, pinecone"],
                cwd=base_dir,
                capture_output=True,
                text=True,
                timeout=8
            )
            if res.returncode == 0:
                return py
        except Exception:
            continue

    return sys.executable

def main():
    print("=" * 60)
    print("🎬 Starting CineMatchez (Smart Movie Recommender)")
    print("=" * 60)

    base_dir = os.path.dirname(os.path.abspath(__file__))
    frontend_dir = os.path.join(base_dir, "frontend")
    python_exe = get_python_executable(base_dir)

    # 1. Start FastAPI Backend
    print(f"\n[1/2] 🚀 Launching FastAPI Backend on http://127.0.0.1:8000 ...")
    print(f"      (Using Python: {python_exe})")
    backend_proc = subprocess.Popen(
        [python_exe, "-m", "uvicorn", "backend.app:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=base_dir
    )

    # Wait for backend to be ready
    backend_ready = False
    for _ in range(35):
        if backend_proc.poll() is not None:
            print("      ❌ Backend process crashed during startup!")
            break
        try:
            r = requests.get("http://127.0.0.1:8000/health", timeout=1)
            if r.status_code == 200:
                backend_ready = True
                print("      ✅ Backend is UP and Healthy!")
                break
        except Exception:
            pass
        time.sleep(1)

    if not backend_ready:
        print("      ⚠️ Backend is taking longer than expected to initialize. Proceeding...")

    # 2. Start Modern React Frontend (Vite)
    use_legacy = "--legacy" in sys.argv
    if use_legacy:
        print("\n[2/2] 🌐 Launching Legacy Streamlit Web UI on http://localhost:8501 ...")
        frontend_proc = subprocess.Popen(
            [python_exe, "-m", "streamlit", "run", "backend/streamlit_app.py", "--server.port", "8501"],
            cwd=base_dir
        )
        print("\n✨ Legacy UI running! Open http://localhost:8501 in your browser.")
    else:
        print("\n[2/2] ⚛️ Launching Modern React UI (Vite) on http://localhost:5173 ...")
        npm_cmd = "npm.cmd" if sys.platform == "win32" else "npm"
        frontend_proc = subprocess.Popen(
            [npm_cmd, "run", "dev"],
            cwd=frontend_dir,
            shell=True
        )
        print("\n✨ Application running!")
        print("   👉 Modern React UI:    http://localhost:5173 (Dev with Hot-Reload)")
        print("   👉 Production Build:   http://127.0.0.1:8000 (Served via FastAPI)")
        print("   👉 Swagger API Docs:   http://127.0.0.1:8000/docs")

        # Automatically open frontend in default browser
        try:
            time.sleep(1)
            webbrowser.open("http://localhost:5173")
        except Exception:
            pass

    print("\nPress Ctrl+C to terminate both services.\n")

    try:
        backend_proc.wait()
        if frontend_proc:
            frontend_proc.wait()
    except KeyboardInterrupt:
        print("\n🛑 Shutting down CineMatchez...")
        if backend_proc:
            backend_proc.terminate()
        if frontend_proc:
            frontend_proc.terminate()
        print("👋 All services stopped.")

if __name__ == "__main__":
    main()

