"""Native launcher. The built UI and API share one origin and one process."""

import os
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

import uvicorn

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
os.chdir(root)
url = "http://127.0.0.1:8000"


def open_when_ready():
    for _ in range(50):
        try:
            with urllib.request.urlopen(url + "/api/health", timeout=0.5) as response:
                if response.status == 200:
                    webbrowser.open(url)
                    return
        except OSError:
            time.sleep(0.2)


if __name__ == "__main__":
    print(
        f"KarigarAI workshop: {url}\nAPI documentation: {url}/docs\nPress Ctrl+C to stop.",
        flush=True,
    )
    if "--no-browser" not in sys.argv:
        threading.Thread(target=open_when_ready, daemon=True).start()
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000)
