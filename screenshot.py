"""Take one picture of the whole dashboard with Microsoft Edge or Chrome, without opening a window.

    streamlit run dashboard.py --server.headless true     in one terminal
    python screenshot.py outputs/dashboard.png            in another

Needs the `websockets` package.
"""
from __future__ import annotations

import argparse
import base64
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from websockets.sync.client import connect

BROWSERS = ["msedge", "google-chrome", "chromium", "chrome",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe"]
READY = "document.querySelector('.page, [data-testid=\"stAlert\"], [data-testid=\"stException\"]') !== null"
HEIGHT = "Math.ceil(document.querySelector('[data-testid=\"stMainBlockContainer\"]').getBoundingClientRect().height)"


def wait_for(get, seconds: float = 40):
    """Keep trying until `get` gives something. The first tries fail while things start up."""
    deadline = time.monotonic() + seconds
    while True:
        try:
            if found := get():
                return found
        except (OSError, StopIteration):
            pass
        if time.monotonic() > deadline:
            raise SystemExit("The dashboard did not appear. Is streamlit running at this address?")
        time.sleep(0.3)


def take(url: str, out: Path, width: int, scale: float) -> None:
    browser = next((found for name in BROWSERS if (found := shutil.which(name))), None)
    if not browser:
        raise SystemExit("Cannot find Microsoft Edge or Chrome.")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        process = subprocess.Popen([browser, "--headless=new", "--remote-debugging-port=0", "--no-first-run",
                                    "--hide-scrollbars", f"--user-data-dir={profile}", "about:blank"],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            port = wait_for(lambda: (Path(profile) / "DevToolsActivePort").read_text().split()[0])
            tabs = wait_for(lambda: json.load(urlopen(f"http://127.0.0.1:{port}/json")))
            address = next(t["webSocketDebuggerUrl"] for t in tabs if t["type"] == "page")
            with connect(address, max_size=None) as page:
                def ask(method: str, **params) -> dict:
                    ask.count += 1
                    page.send(json.dumps({"id": ask.count, "method": method, "params": params}))
                    while (answer := json.loads(page.recv())).get("id") != ask.count:
                        pass
                    return answer.get("result", {})
                ask.count = 0

                def value(code: str):
                    return ask("Runtime.evaluate", expression=code).get("result", {}).get("value")

                def resize(height: int) -> None:
                    ask("Emulation.setDeviceMetricsOverride", width=width, height=height,
                        deviceScaleFactor=scale, mobile=False)

                resize(900)
                ask("Page.navigate", url=url)
                wait_for(lambda: value(READY))
                time.sleep(1.5)                  # let fonts and the layout settle
                resize(value(HEIGHT))
                time.sleep(0.5)
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(base64.b64decode(ask("Page.captureScreenshot", format="png")["data"]))
                ask("Browser.close")
        finally:
            try:
                process.wait(10)
            except subprocess.TimeoutExpired:
                process.kill()
    print(f"Saved {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--url", default="http://localhost:8501")
    parser.add_argument("--width", type=int, default=1440)
    parser.add_argument("--scale", type=float, default=1.0, help="2 gives a sharper picture")
    args = parser.parse_args()
    take(args.url, args.out, args.width, args.scale)
