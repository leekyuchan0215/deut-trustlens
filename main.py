"""Local entry point equivalent to running Uvicorn in backend/."""

import subprocess
import sys
from pathlib import Path

if __name__ == "__main__":
    raise SystemExit(
        subprocess.call(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
            cwd=Path(__file__).resolve().parent / "backend",
        )
    )
