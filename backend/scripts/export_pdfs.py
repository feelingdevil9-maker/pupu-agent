"""Export Markdown docs into styled print-ready PDFs via local headless Chromium/Edge."""
import html
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

BROWSER_CANDIDATES = [
    "/Users/cuijiansheng/Library/Caches/ms-playwright/chromium-1255/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
    "/Users/cuijiansheng/Library/Caches/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-mac-arm64/chrome-headless-shell",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
]

CSS = """
@page {
  size: A4;
  margin: 18mm 17mm 19mm 17mm;
}
* { box-sizing: border-box; }
body {
  font-family: "PingFang SC", "Hiragino Sans GB", -apple-system, BlinkMacSystemFont, sans-serif;
  color: #36312d;
  background: #ffffff;
  font-size: 10.2pt;
  line-height: 1.72;
  margin: 0;
}
.cover-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-bottom: 10px;
  margin-bottom: 18px;
  border-bottom: 2px solid #e7d8cb;
  font-size: 9pt;
  color: #9b666a;
  letter-spacing: 0.6px;
}
h1 {
  font-size: 20pt;
  font-weight: 700;
  color: #2f2823;
  margin: 4px 0 14px;
  line-height: 1.35;
}
h2 {
  font-size: 13.5pt;
  font-weight: 700;
  color: #7c464a;
  margin: 22px 0 10px;
  padding: 5px 0 5px 10px;
  border-left: 3.5px solid #b57b7f;
  background: #fbf6f2;
  border-radius: 0 6px 6px 0;
  break-after: avoid;
}
h3 {
  font-size: 11.2pt;
  font-weight: 600;
  color: #463a33;
  margin: 14px 0 7px;
  break-after: avoid;
}
h4 {
  font-size: 10.3pt;
  font-weight: 600;
  color: #69564a;
  margin: 11px 0 5px;
  break-after: avoid;
}
p { margin: 6px 0 9px; text-align: justify; }
blockquote {
  margin: 10px 0 14px;
  padding: 10px 14px;
  background: #faf4ed;
  border-left: 3.5px solid #cfa894;
  border-radius: 0 8px 8px 0;
  color: #5b4d43;
  font-size: 9.6pt;
  break-inside: avoid;
}
blockquote p { margin: 2px 0; }
ul, ol {
  margin: 6px 0 10px;
  padding-left: 20px;
}
li { margin: 4px 0; }
code {
  font-family: "SF Mono", Menlo, Monaco, monospace;
  font-size: 8.8pt;
  background: #f5efe8;
  color: #7d484c;
  padding: 1px 5px;
  border-radius: 4px;
}
pre {
  background: #f8f4ee;
  border: 1px solid #e7ddd1;
  border-radius: 8px;
  padding: 11px 13px;
  font-size: 8.4pt;
  line-height: 1.55;
  overflow-x: auto;
  white-space: pre-wrap;
  break-inside: avoid;
}
pre code { background: none; padding: 0; color: #433a33; }
table {
  width: 100%;
  border-collapse: collapse;
  margin: 12px 0 16px;
  font-size: 9.2pt;
  line-height: 1.55;
  break-inside: auto;
}
thead { display: table-header-group; }
tr { break-inside: avoid; }
th {
  background: #f3e9e2;
  color: #5e383b;
  font-weight: 600;
  text-align: left;
  padding: 8px 10px;
  border: 1px solid #e2d3c8;
}
td {
  padding: 7px 10px;
  border: 1px solid #eadfd6;
  vertical-align: top;
}
tr:nth-child(even) td { background: #fdfaf6; }
hr {
  border: 0;
  border-top: 1px dashed #dfd4c8;
  margin: 16px 0;
}
.diagram-card {
  margin: 14px 0 18px;
  padding: 12px;
  border: 1px solid #e5dad0;
  border-radius: 10px;
  background: #fffdfb;
  break-inside: avoid;
}
.diagram-title {
  font-size: 9.5pt;
  font-weight: 600;
  color: #7c464a;
  margin-bottom: 8px;
}
a { color: #8c5357; text-decoration: none; border-bottom: 1px dotted #cca7a9; }
"""


def inline_fmt(text: str) -> str:
    text = text.replace("$S_{\\max}$", "<i>S</i><sub>max</sub>")
    text = text.replace("$\\Delta \\le 5\\%$", "Δ ≤ 5%")
    parts: list[str] = []
    pos = 0
    for m in re.finditer(r"`([^`]+)`|\[([^\]]+)\]\(([^)]+)\)", text):
        parts.append(html.escape(text[pos : m.start()]))
        if m.group(1) is not None:
            parts.append(f"<code>{html.escape(m.group(1))}</code>")
        else:
            label = html.escape(m.group(2))
            href = m.group(3)
            if href.startswith("file://"):
                parts.append(f"<code>{label}</code>")
            else:
                parts.append(f'<a href="{html.escape(href)}">{label}</a>')
        pos = m.end()
    parts.append(html.escape(text[pos:]))
    out = "".join(parts)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", out)
    out = out.replace("&lt;br&gt;", "<br/>").replace("&lt;br/&gt;", "<br/>")
    return out


def md_to_html(md_text: str, subtitle: str) -> str:
    lines = md_text.splitlines()
    blocks: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        if stripped.startswith('<div class="diagram-card">'):
            raw_html = [line]
            i += 1
            depth = 1
            while i < len(lines) and depth > 0:
                cur = lines[i]
                raw_html.append(cur)
                depth += cur.count("<div") - cur.count("</div>")
                i += 1
            blocks.append("\n".join(raw_html))
            continue

        if stripped.startswith("```"):
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(html.escape(lines[i]))
                i += 1
            i += 1
            blocks.append("<pre><code>" + "\n".join(code_lines) + "</code></pre>")
            continue

        if stripped in ("---", "***"):
            blocks.append("<hr/>")
            i += 1
            continue

        if m := re.match(r"^(#{1,4})\s+(.+)$", line):
            lvl = len(m.group(1))
            blocks.append(f"<h{lvl}>{inline_fmt(m.group(2).strip())}</h{lvl}>")
            i += 1
            continue

        if stripped.startswith(">"):
            q_lines = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                q_lines.append(inline_fmt(lines[i].strip().lstrip(">").strip()))
                i += 1
            blocks.append("<blockquote><p>" + "<br/>".join(q_lines) + "</p></blockquote>")
            continue

        if "|" in stripped and i + 1 < len(lines) and re.match(r"^\|?\s*:?-{2,}:?\s*\|", lines[i + 1].strip()):
            def split_row(r: str) -> list[str]:
                r = r.strip()
                if r.startswith("|"):
                    r = r[1:]
                if r.endswith("|"):
                    r = r[:-1]
                return [c.strip() for c in r.split("|")]

            headers = split_row(lines[i])
            i += 2
            rows = []
            while i < len(lines) and "|" in lines[i].strip() and lines[i].strip():
                rows.append(split_row(lines[i]))
                i += 1
            th_html = "".join(f"<th>{inline_fmt(h)}</th>" for h in headers)
            tr_html = "".join(
                "<tr>" + "".join(f"<td>{inline_fmt(c)}</td>" for c in row) + "</tr>"
                for row in rows
            )
            blocks.append(f"<table><thead><tr>{th_html}</tr></thead><tbody>{tr_html}</tbody></table>")
            continue

        if re.match(r"^[-*]\s+", line):
            items = []
            while i < len(lines):
                m_li = re.match(r"^[-*]\s+(.*)$", lines[i])
                if not m_li:
                    break
                li_parts = [inline_fmt(m_li.group(1))]
                i += 1
                sub_items = []
                while i < len(lines):
                    cur = lines[i]
                    if re.match(r"^\s{2,}[-*]\s+", cur):
                        sub_txt = re.sub(r"^\s{2,}[-*]\s+", "", cur)
                        sub_items.append(f"<li>{inline_fmt(sub_txt)}</li>")
                        i += 1
                    elif re.match(r"^\s{2,}\d+\.\s+", cur):
                        if sub_items:
                            li_parts.append("<ul>" + "".join(sub_items) + "</ul>")
                            sub_items = []
                        sub_txt = re.sub(r"^\s{2,}\d+\.\s+", "", cur)
                        sub_items.append(f"<li>{inline_fmt(sub_txt)}</li>")
                        i += 1
                    elif not cur.strip() and i + 1 < len(lines) and re.match(r"^[-*]\s+", lines[i + 1]):
                        i += 1
                        break
                    else:
                        break
                if sub_items:
                    li_parts.append("<ul>" + "".join(sub_items) + "</ul>")
                items.append("<li>" + "".join(li_parts) + "</li>")
            blocks.append("<ul>" + "".join(items) + "</ul>")
            continue

        if m_first := re.match(r"^(\d+)\.\s+", line):
            start_num = int(m_first.group(1))
            items = []
            while i < len(lines):
                m_li = re.match(r"^\d+\.\s+(.*)$", lines[i])
                if not m_li:
                    break
                li_parts = [inline_fmt(m_li.group(1))]
                i += 1
                sub_items = []
                while i < len(lines):
                    cur = lines[i]
                    if re.match(r"^\s{2,}[-*]\s+", cur):
                        sub_txt = re.sub(r"^\s{2,}[-*]\s+", "", cur)
                        sub_items.append(f"<li>{inline_fmt(sub_txt)}</li>")
                        i += 1
                    elif re.match(r"^\s{2,}\S", cur):
                        li_parts.append("<br/>" + inline_fmt(cur.strip()))
                        i += 1
                    elif not cur.strip() and i + 1 < len(lines) and re.match(r"^\d+\.\s+", lines[i + 1]):
                        i += 1
                        break
                    else:
                        break
                if sub_items:
                    li_parts.append("<ul>" + "".join(sub_items) + "</ul>")
                items.append("<li>" + "".join(li_parts) + "</li>")
            start_attr = f' start="{start_num}"' if start_num != 1 else ""
            blocks.append(f"<ol{start_attr}>" + "".join(items) + "</ol>")
            continue

        p_lines = []
        while (
            i < len(lines)
            and lines[i].strip()
            and not re.match(r"^(#{1,4}\s+|```|>|[-*]\s+|\d+\.\s+|---|<div class=\"diagram-card\">)", lines[i].strip())
        ):
            if "|" in lines[i] and i + 1 < len(lines) and re.match(r"^\|?\s*:?-{2,}:?\s*\|", lines[i + 1].strip()):
                break
            p_lines.append(inline_fmt(lines[i].strip()))
            i += 1
        blocks.append("<p>" + "<br/>".join(p_lines) + "</p>")

    body = "\n".join(blocks)
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<title>{html.escape(subtitle)}</title>
<style>{CSS}</style>
</head>
<body>
<div class="cover-bar"><span>扑扑 · Pupu（Personal Shopping Agent）</span><span>{html.escape(subtitle)} · 2026-12-06</span></div>
{body}
</body>
</html>"""


def find_browser() -> str:
    for c in BROWSER_CANDIDATES:
        if Path(c).exists():
            return c
    raise FileNotFoundError("未找到可用的 Chromium/Edge 无头浏览器以渲染 PDF")


def render_pdf(md_path: Path, pdf_path: Path, subtitle: str) -> None:
    browser = find_browser()
    html_text = md_to_html(md_path.read_text(encoding="utf-8"), subtitle)
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tmp:
        tmp.write(html_text)
        tmp_path = Path(tmp.name)
    try:
        subprocess.run(
            [
                browser,
                "--headless",
                "--disable-gpu",
                "--no-sandbox",
                f"--print-to-pdf={pdf_path}",
                "--no-pdf-header-footer",
                tmp_path.as_uri(),
            ],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    finally:
        tmp_path.unlink(missing_ok=True)
    print(f"Exported PDF: {pdf_path} ({pdf_path.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    render_pdf(
        ROOT / "头脑风暴和产品思考构想.md",
        ROOT / "扑扑_头脑风暴与产品思考构想.pdf",
        "产品构想与商业化头脑风暴",
    )
    render_pdf(
        ROOT / "系统架构与界面技术方案.md",
        ROOT / "扑扑_策略架构与技术实现文档.pdf",
        "核心策略架构与技术实现文档",
    )
