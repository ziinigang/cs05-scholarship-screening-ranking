"""Optional integration check. Run python -m tests.geography_browser with Chrome installed."""
import logging
import os
import re
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

from flask import render_template_string
from werkzeug.serving import make_server

from tests.helpers import PASSWORD, make_client


def main():
    chrome = os.environ.get("CHROME_PATH") or shutil.which("google-chrome") or shutil.which("chromium")
    chrome = chrome or r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    if not Path(chrome).is_file():
        raise SystemExit("Set CHROME_PATH to your Chrome or Chromium executable.")
    page = Path(__file__).with_name("geography_browser.html").read_text(encoding="utf-8")
    logging.disable(logging.INFO)
    for width in (390, 1344):
        client, tmp, patches = make_client()
        with tmp, patches, tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
            app = client.application

            @app.get("/browser-check")
            def check():
                return render_template_string(page, width=width, password=PASSWORD)

            with make_server("127.0.0.1", 0, app, threaded=True) as server:
                worker = threading.Thread(target=server.serve_forever, daemon=True)
                worker.start()
                try:
                    result = subprocess.run([
                        chrome, "--headless", "--disable-background-networking", "--no-first-run",
                        "--no-default-browser-check", "--disable-sync", "--disable-gpu",
                        "--user-data-dir=" + profile, "--window-size=1440,960",
                        "--virtual-time-budget=30000", "--dump-dom",
                        f"http://127.0.0.1:{server.server_port}/browser-check",
                    ], capture_output=True, timeout=60, check=True)
                finally:
                    server.shutdown()
                    worker.join()
                match = re.search(rb'data-result="([^"]+)"', result.stdout)
                status = match[1].decode() if match else "Browser did not complete"
                print(width, status)
                if status != "PASS":
                    raise SystemExit(1)


if __name__ == "__main__":
    main()
