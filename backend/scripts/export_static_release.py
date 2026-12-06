"""Build both standard frontend/dist and standalone static HTML + GitHub Pages site."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
DIST_STATIC = FRONTEND / "dist-static"
GH_PAGES_DIR = ROOT / "github-pages"
STANDALONE_HTML = ROOT / "扑扑_Pupu_纯静态演示版.html"


def build_static() -> None:
    subprocess.run(["npm", "run", "build"], cwd=FRONTEND, check=True)
    subprocess.run(["npx", "vite", "build", "--config", "vite.static.config.ts"], cwd=FRONTEND, check=True)

    css_files = sorted((DIST_STATIC / "assets").glob("*.css"))
    js_path = DIST_STATIC / "assets" / "app.js"
    if not css_files or not js_path.exists():
        raise FileNotFoundError("dist-static/assets 缺少 CSS 或 app.js 产物")

    css_text = "\n".join(p.read_text(encoding="utf-8") for p in css_files)
    js_text = js_path.read_text(encoding="utf-8")
    # Escape closing script/style sequences safely when embedding inline into HTML.
    safe_css = css_text.replace("</style", "<\\/style").replace("</STYLE", "<\\/STYLE")
    safe_js = js_text.replace("</script", "<\\/script").replace("</SCRIPT", "<\\/SCRIPT")

    single_html = (
        "<!doctype html>\n"
        '<html lang="zh-CN">\n'
        "<head>\n"
        '<meta charset="UTF-8"/>\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1.0"/>\n'
        '<meta name="theme-color" content="#f6f3ef"/>\n'
        "<title>扑扑 · Pupu — 个人美妆与礼赠买手（纯静态演示版）</title>\n"
        f"<style>{safe_css}</style>\n"
        "</head>\n"
        "<body>\n"
        '<div id="root"></div>\n'
        f"<script defer>{safe_js}</script>\n"
        "</body>\n"
        "</html>\n"
    )

    STANDALONE_HTML.write_text(single_html, encoding="utf-8")

    GH_PAGES_DIR.mkdir(parents=True, exist_ok=True)
    (GH_PAGES_DIR / "index.html").write_text(single_html, encoding="utf-8")
    (GH_PAGES_DIR / ".nojekyll").write_text("", encoding="utf-8")

    shutil.rmtree(DIST_STATIC, ignore_errors=True)
    size_kb = STANDALONE_HTML.stat().st_size // 1024
    print(f"Built standalone HTML: {STANDALONE_HTML} ({size_kb} KB)")
    print(f"Built GitHub Pages bundle: {GH_PAGES_DIR}/index.html + .nojekyll")


if __name__ == "__main__":
    build_static()
