"""Render report/report.md to report/report.pdf (12pt Times New Roman, 2.5 cm margins).

Run from the repo root:  make report   (reruns the analysis first)  or  python report/build_report.py
Fails if headline numbers quoted in report.md no longer match the exported data.
"""
import shutil
import subprocess
import sys
from pathlib import Path

import mistune  # installed with nbconvert
import pandas as pd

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
@page { size: A4; margin: 2.5cm; }
body { font: 12pt/1.35 'Times New Roman', Times, serif; color: #000; }
h1 { font-size: 26pt; margin-top: 5cm; } h2 { font-size: 15pt; margin: 14pt 0 4pt; } h3 { font-size: 12.5pt; margin: 10pt 0 3pt; }
p, li { text-align: justify; margin: 4pt 0; }
table { border-collapse: collapse; width: 100%; font-size: 10.5pt; margin: 6pt 0; page-break-inside: avoid; }
th, td { border: 1px solid #999; padding: 2pt 5pt; vertical-align: top; } th { background: #eee; }
code { font-size: 10pt; } a { color: #000; }
figure { text-align: center; margin: 6pt 0; page-break-inside: avoid; } img { max-width: 100%; }
figcaption { font-size: 10.5pt; font-style: italic; }
.title { text-align: center; } .title h2 { font-weight: normal; }
.pb { page-break-before: always; }
"""
html_path = HERE / "report.html"  # beside report.md so ../outputs image paths resolve
html_path.write_text(f"<!doctype html><meta charset='utf-8'><style>{CSS}</style>{mistune.html(md)}", encoding="utf-8")

# ponytail: uses a local Chrome/Chromium for HTML->PDF; swap for pandoc+LaTeX if a machine has no Chrome.
chrome = next((c for c in ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                           shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chromium-browser")]
               if c and Path(c).exists()), None)
if not chrome:
    sys.exit(f"Wrote {html_path}; install Chrome/Chromium to produce the PDF.")
pdf = HERE / "report.pdf"
subprocess.run([chrome, "--headless", "--disable-gpu", "--no-pdf-header-footer", "--allow-file-access-from-files",
                f"--print-to-pdf={pdf}", html_path.as_uri()], check=True, capture_output=True)
print(f"Wrote {pdf}")
