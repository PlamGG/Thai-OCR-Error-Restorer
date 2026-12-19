#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Build Technical Case Study PDF for DuckerOCR-Thai-Restore
Typography: Prompt (Headings) + Sarabun (Body) + JetBrains Mono (Code)
Theme: Modern Tech White with Embedded High-Resolution 300 DPI Figures
Post-processing: Stamped running header & footer (หน้า X / Y) via PyMuPDF
"""

import os
import sys
import re
import base64
import subprocess
import markdown
import fitz

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DOCS_MD = os.path.join(BASE_DIR, "DOCS.md")
IMAGES_DIR = os.path.join(BASE_DIR, "docs", "images")
TEMP_HTML = os.path.join(BASE_DIR, "temp_doc.html")
TEMP_PDF = os.path.join(BASE_DIR, "temp_raw.pdf")
FINAL_PDF = os.path.join(BASE_DIR, "Thai_OCR_Error_Restorer_Documentation.pdf")
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
FONT_REGULAR = r"C:\Windows\Fonts\LeelawUI.ttf"
FONT_BOLD = r"C:\Windows\Fonts\LeelaUIb.ttf"


def get_base64_image(img_filename: str) -> str:
    path = os.path.join(IMAGES_DIR, img_filename)
    if not os.path.exists(path):
        print(f"Warning: image not found {path}")
        return ""
    with open(path, "rb") as f:
        encoded = base64.b64encode(f.read()).decode("utf-8")
    return f"data:image/png;base64,{encoded}"


def convert_markdown_to_html(md_text: str) -> str:
    def replace_img(match):
        alt = match.group(1)
        src = match.group(2)
        filename = os.path.basename(src)
        b64 = get_base64_image(filename)
        if b64:
            return f'<figure class="doc-figure"><img src="{b64}" alt="{alt}" /><figcaption>{alt}</figcaption></figure>'
        return match.group(0)

    md_text = re.sub(r'!\[(.*?)\]\((.*?)\)', replace_img, md_text)

    html_content = markdown.markdown(
        md_text,
        extensions=["tables", "fenced_code", "nl2br", "sane_lists"]
    )
    return html_content


def build_full_html(body_html: str) -> str:
    css = """
    @import url('https://fonts.googleapis.com/css2?family=Prompt:wght@400;500;600;700&family=Sarabun:ital,wght@0,300;0,400;0,500;0,600;0,700;1,400&family=JetBrains+Mono:wght@400;500;600&display=swap');

    @page {
        size: A4 portrait;
        margin-top: 22mm;
        margin-bottom: 22mm;
        margin-left: 18mm;
        margin-right: 18mm;
    }

    * {
        box-sizing: border-box;
    }

    body {
        font-family: 'Sarabun', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
        font-size: 10pt;
        line-height: 1.68;
        color: #0f172a;
        background-color: #ffffff;
        margin: 0;
        padding: 0;
        -webkit-print-color-adjust: exact;
        print-color-adjust: exact;
    }

    h1, h2, h3, h4 {
        font-family: 'Prompt', sans-serif;
        color: #0f172a;
        margin-top: 1.5em;
        margin-bottom: 0.5em;
        font-weight: 600;
        line-height: 1.35;
        break-inside: avoid;
        break-after: avoid;
    }

    h1 {
        font-size: 20pt;
        font-weight: 700;
        color: #1e3a8a;
        border-bottom: 2.5px solid #2563eb;
        padding-bottom: 6px;
        margin-top: 0;
        margin-bottom: 0.4em;
    }

    h2 {
        font-size: 13.5pt;
        font-weight: 600;
        color: #1e40af;
        border-bottom: 1px solid #e2e8f0;
        padding-bottom: 4px;
        margin-top: 1.8em;
    }

    h3 {
        font-size: 11pt;
        font-weight: 600;
        color: #2563eb;
        margin-top: 1.2em;
    }

    h4 {
        font-size: 10pt;
        font-weight: 600;
        color: #334155;
    }

    p {
        margin-top: 0.4em;
        margin-bottom: 0.7em;
        text-align: justify;
    }

    strong {
        font-weight: 600;
        color: #0f172a;
    }

    hr {
        border: none;
        border-top: 1px solid #e2e8f0;
        margin: 1.8em 0;
    }

    table {
        width: 100%;
        border-collapse: collapse;
        margin: 1.2em 0;
        font-size: 8.8pt;
        line-height: 1.45;
        break-inside: avoid;
    }

    th, td {
        border: 1px solid #cbd5e1;
        padding: 6px 10px;
        text-align: left;
        vertical-align: top;
    }

    th {
        background-color: #f1f5f9;
        font-family: 'Prompt', sans-serif;
        font-weight: 600;
        color: #1e293b;
        border-bottom: 1.5px solid #94a3b8;
    }

    tr:nth-child(even) td {
        background-color: #f8fafc;
    }

    pre {
        background-color: #0f172a;
        color: #f8fafc;
        border-radius: 6px;
        padding: 10px 14px;
        overflow-x: auto;
        font-size: 8.2pt;
        line-height: 1.48;
        border: 1px solid #334155;
        margin: 1em 0;
        break-inside: avoid;
    }

    code {
        font-family: 'JetBrains Mono', Consolas, Monaco, monospace;
    }

    p code, li code, td code {
        background-color: #f1f5f9;
        color: #0f172a;
        border: 1px solid #e2e8f0;
        padding: 1px 4px;
        border-radius: 3px;
        font-size: 8.5pt;
    }

    blockquote {
        margin: 1em 0;
        padding: 8px 14px;
        background-color: #f8fafc;
        border-left: 4px solid #2563eb;
        color: #334155;
        font-size: 9.2pt;
        border-radius: 0 4px 4px 0;
        break-inside: avoid;
    }

    blockquote p {
        margin: 0.2em 0;
    }

    ul, ol {
        margin-top: 0.3em;
        margin-bottom: 0.7em;
        padding-left: 1.5em;
    }

    li {
        margin-bottom: 0.3em;
    }

    .doc-figure {
        margin: 1.4em auto;
        text-align: center;
        break-inside: avoid;
        page-break-inside: avoid;
    }

    .doc-figure img {
        max-width: 96%;
        height: auto;
        border-radius: 6px;
        border: 1px solid #cbd5e1;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);
    }

    .doc-figure figcaption {
        font-size: 8.5pt;
        color: #475569;
        margin-top: 6px;
        font-family: 'Prompt', sans-serif;
        font-style: italic;
    }
    """

    return f"""<!DOCTYPE html>
<html lang="th">
<head>
<meta charset="UTF-8">
<title>Thai OCR Error Restorer - Technical Case Study & Architecture Document</title>
<style>
{css}
</style>
</head>
<body>
{body_html}
</body>
</html>
"""


def render_html_to_pdf(html_path: str, pdf_path: str):
    print("Rendering HTML to PDF via Chrome Headless...")
    file_url = "file:///" + html_path.replace("\\", "/")
    cmd = [
        CHROME_PATH,
        "--headless=new",
        "--no-sandbox",
        "--disable-gpu",
        "--no-pdf-header-footer",
        "--virtual-time-budget=5000",
        f"--print-to-pdf={pdf_path}",
        file_url
    ]
    subprocess.run(cmd, check=True)
    print(f"Raw PDF rendered: {os.path.getsize(pdf_path)} bytes")


def stamp_headers_and_footers(input_pdf: str, output_pdf: str):
    print("Stamping running headers and footers with PyMuPDF...")
    doc = fitz.open(input_pdf)
    total_pages = len(doc)
    print(f"Total pages: {total_pages}")

    font_reg_name = "leela"
    font_bold_name = "leela_b"

    for i, page in enumerate(doc):
        page_num = i + 1
        rect = page.rect
        width = rect.width
        height = rect.height

        header_text = "DuckerOCR-Thai-Restore | Technical Case Study & System Architecture Document"
        footer_left = "PlamGG / Thai-OCR-Error-Restorer (Production Portfolio Showcase)"
        footer_right = f"หน้า {page_num} / {total_pages}"

        page.insert_font(fontname=font_reg_name, fontfile=FONT_REGULAR)
        page.insert_font(fontname=font_bold_name, fontfile=FONT_BOLD)

        page.insert_text(fitz.Point(50, 32), header_text, fontname=font_reg_name, fontsize=8, color=(0.35, 0.40, 0.48))
        page.draw_line(fitz.Point(50, 38), fitz.Point(width - 50, 38), color=(0.85, 0.88, 0.92), width=0.6)
        page.draw_line(fitz.Point(50, height - 36), fitz.Point(width - 50, height - 36), color=(0.85, 0.88, 0.92), width=0.6)
        page.insert_text(fitz.Point(50, height - 24), footer_left, fontname=font_reg_name, fontsize=8, color=(0.35, 0.40, 0.48))
        page.insert_text(fitz.Point(width - 95, height - 24), footer_right, fontname=font_bold_name, fontsize=8, color=(0.20, 0.25, 0.32))

    doc.save(output_pdf)
    doc.close()
    print(f"Final publication PDF generated at: {output_pdf}")


def main():
    print("Reading DOCS.md...")
    with open(DOCS_MD, "r", encoding="utf-8") as f:
        md_text = f.read()

    print("Converting Markdown to HTML with embedded images...")
    body_html = convert_markdown_to_html(md_text)
    full_html = build_full_html(body_html)

    with open(TEMP_HTML, "w", encoding="utf-8") as f:
        f.write(full_html)
    print(f"Wrote temporary HTML to {TEMP_HTML}")

    render_html_to_pdf(TEMP_HTML, TEMP_PDF)
    stamp_headers_and_footers(TEMP_PDF, FINAL_PDF)

    for temp in [TEMP_HTML, TEMP_PDF]:
        if os.path.exists(temp):
            try:
                os.remove(temp)
            except Exception:
                pass

    print("All done successfully!")


if __name__ == "__main__":
    main()
