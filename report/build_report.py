"""Render report/report.md to report/report.pdf (12pt Times New Roman, 2.5 cm margins).

Run from the repo root:  make report   (reruns the analysis first)  or  python report/build_report.py
Fails if headline numbers quoted in report.md no longer match the exported data.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import mistune  # installed with nbconvert
import pandas as pd
from pypdf import PdfReader  # installed with the dashboard requirements

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
md = (HERE / "report.md").read_text(encoding="utf-8")

# Headline numbers in the text must still match the data.
jobs = pd.read_csv(ROOT / "data/analysis/export/data_jobs.csv", low_memory=False)
checks = {
    "38,787": len(pd.read_csv(ROOT / "data/analysis/export/all_jobs.csv", usecols=["id"])),
    "2,668": len(jobs),
    "546": (jobs.tier == "A").sum(),
    "2,122": (jobs.tier == "B").sum(),
}
for text, value in checks.items():
    assert f"{value:,}" == text and text in md, f"report.md says {text}, data says {value:,}"

CSS = """
@page { size: A4; margin: 2.5cm; @bottom-center { content: counter(page); font: 10pt 'Times New Roman', Times, serif; } }
@page :first { @bottom-center { content: none; } }
body { font: 12pt/1.28 'Times New Roman', Times, serif; color: #000; margin: 0; }
h2, h3 { break-after: avoid; line-height: 1.2; } h2 { font-size: 16pt; margin: 18pt 0 5pt; } h3 { font-size: 12.5pt; margin: 10pt 0 3pt; }
p { text-align: justify; } p, li { margin: 4pt 0; orphans: 2; widows: 2; } ul { margin: 4pt 0; padding-left: 16pt; }
a { color: #1f5a8a; text-decoration: none; } sup { font-size: 8.5pt; line-height: 0; }
pre { margin: 4pt 0; } code { font-size: 10pt; }

/* Tables: horizontal rules only. One caption style for tables (above) and figures (below). */
table { border-collapse: collapse; font-size: 11pt; line-height: 1.25; margin: 3pt 0 10pt; break-inside: avoid; border-top: 1pt solid #000; border-bottom: 1pt solid #000; }
th { text-align: left; border-bottom: 0.5pt solid #000; } th, td { padding: 2.5pt 18pt 2.5pt 0; vertical-align: top; }
th:last-child, td:last-child { padding-right: 0; }
.caption, figcaption { font-size: 10.5pt; line-height: 1.25; text-align: left; }
.caption { margin: 8pt 0 3pt; break-after: avoid; }
figure { margin: 8pt 0 10pt; break-inside: avoid; } img { display: block; width: 100%; } figcaption { margin-top: 4pt; }

/* Cover: centred title block, with the contents filling the rest of the page. */
.title, .title p { text-align: center; } .title p { margin: 3pt 0; }
h1 { font-size: 32pt; line-height: 1.1; margin: 40pt 0 6pt; } .title .subtitle { font-size: 16pt; margin-bottom: 30pt; }
.title table { margin: 6pt auto 16pt; border: 0; font-size: 12pt; } .title th { display: none; } .title td { text-align: left; }
.toc { margin-top: 34pt; border-top: 1pt solid #000; padding-top: 10pt; } .toc p { font-size: 14pt; font-weight: bold; margin: 0 0 6pt; }
.toc a { display: flex; color: #000; margin: 4pt 0; } .toc i { flex: 1; border-bottom: 1pt dotted #888; margin: 0 5pt 4pt; }

.references p { text-align: left; overflow-wrap: anywhere; padding-left: 1cm; text-indent: -1cm; margin: 6pt 0; }
.reflection { break-inside: avoid; }
.pb { break-before: page; } .pb + h2 { margin-top: 0; }
"""
body = mistune.html(md).replace("<p><strong>Table ", '<p class="caption"><strong>Table ')
headings = re.findall(r"<h2>(.*?)</h2>", body)
for i, text in enumerate(headings):
    body = body.replace(f"<h2>{text}</h2>", f'<h2 id="s{i}">{text}</h2>', 1)
html_path = HERE / "report.html"  # beside report.md so ../outputs image paths resolve

# ponytail: uses a local Chromium browser for HTML->PDF; swap for pandoc+LaTeX if a machine has none.
chrome = next((c for c in ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                           "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                           shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chromium-browser")]
               if c and Path(c).exists()), None)
if not chrome:
    sys.exit("Install Chrome, Edge or Chromium to produce the PDF.")
pdf = HERE / "report.pdf"


def render(pages):
    toc = "".join(f'<a href="#s{i}">{text}<i></i>{pages[i]}</a>' for i, text in enumerate(headings))
    page = body.replace("<!-- toc -->", f'<div class="toc"><p>Contents</p>{toc}</div>')
    html_path.write_text(f"<!doctype html><html lang='en'><meta charset='utf-8'><title>CareerMapVN</title><style>{CSS}</style>{page}",
                         encoding="utf-8")
    subprocess.run([chrome, "--headless", "--disable-gpu", "--no-pdf-header-footer", "--allow-file-access-from-files",
                    "--generate-pdf-document-outline", f"--print-to-pdf={pdf}", html_path.as_uri()], check=True, capture_output=True)
    reader = PdfReader(pdf)
    return [reader.get_destination_page_number(reader.named_destinations[f"/s{i}"]) + 1 for i in range(len(headings))]


# Chrome cannot print page numbers in a table of contents, so render once to find them and again to fill them in.
pages = render([0] * len(headings))
assert render(pages) == pages, "page numbers moved between the two renders"
print(f"Wrote {pdf}")
