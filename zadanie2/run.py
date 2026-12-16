"""Spustí všetky služby naraz na tomto počítači. Ukončenie: Ctrl+C."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SERVICES = {"gateway": 8000, "model-service": 8001, "file-service": 8002, "chat-service": 8003,
            "evaluation-service": 8004, "runtime-service": 8005}

processes = [
    subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--app-dir", f"services/{name}",
                      "--host", "127.0.0.1", "--port", str(port)], cwd=ROOT)
    for name, port in SERVICES.items()
]
print("Gateway beží na http://127.0.0.1:8000/docs  (Ctrl+C ukončí všetky služby)")
try:
    for process in processes:
        process.wait()
except KeyboardInterrupt:
    for process in processes:
        process.terminate()
