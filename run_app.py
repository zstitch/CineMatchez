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

def main():
    print("=" * 60)
    print("🎬 Starting CineMatchez (Smart Movie Recommender)")
    print("=" * 60)


    base_dir = os.path.dirname(os.path.abspath(__file__))
    frontend_dir = os.path.join(base_dir, "frontend")

    # 1. Start FastAPI Backend
    print("\n[1/2] 🚀 Launching FastAPI Backend on http://127.0.0.1:8000 ...")
    backend_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.app:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=base_dir
    )

    # Wait for backend to be ready
    backend_ready = False
    for _ in range(30):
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
            [sys.executable, "-m", "streamlit", "run", "backend/streamlit_app.py", "--server.port", "8501"],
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

