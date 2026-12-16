"""Write docs/architecture.html: the /architecture page as one self-contained file.

    python -m scripts.export_architecture

The page is rendered by the real app (signed out), and the stylesheet and fonts it links to are
inlined, so the file opens in any browser, light or dark mode, without the server.
"""
import base64
import os
import re
import tempfile

import config
from app import create_app

OUT = os.path.join(config.BASE_DIR, "docs", "architecture.html")
STATIC = os.path.join(config.BASE_DIR, "static")


def _inline_fonts(css):
    def embed(match):
        path = os.path.join(STATIC, match.group(1).split("/static/", 1)[1])
        with open(path, "rb") as handle:
            data = base64.b64encode(handle.read()).decode("ascii")
        return f'url("data:font/woff2;base64,{data}")'
    return re.sub(r'url\("(/static/fonts/[^"]+)"\)', embed, css)


def export(out=OUT):
    with tempfile.TemporaryDirectory() as tmp:
        app = create_app(os.path.join(tmp, "export.db"), auto_seed=False)
        html = app.test_client().get("/architecture").get_data(as_text=True)
    with open(os.path.join(STATIC, "css", "style.css"), encoding="utf-8") as handle:
        css = _inline_fonts(handle.read())
    html = re.sub(r'<link rel="stylesheet" href="/static/css/style.css">',
                  lambda _: f"<style>\n{css}\n</style>", html)
    html = re.sub(r'<link rel="preload"[^>]*>\s*', "", html)
    html = re.sub(r'<script src="/static/js/app.js"></script>', "", html)
    html = html.replace('href="/', 'href="https://cs05-scholarship-screening-ranking.onrender.com/')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as handle:
        handle.write("\n".join(line.rstrip() for line in html.splitlines()) + "\n")
    return out


if __name__ == "__main__":
    print("Wrote", export())
