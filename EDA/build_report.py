"""Assemble every EDA section into one self-contained HTML report.

Run:  .venv/bin/python EDA/build_report.py
Out:  EDA/output/eda_report.html
"""
import datetime as dt
import sys
from pathlib import Path

from plotly.offline import get_plotlyjs

sys.path.insert(0, str(Path(__file__).parent))
import theme  # noqa: E402  (registers Plotly template)
import s00_data_integrity  # noqa: E402

SECTIONS = [s00_data_integrity]  # append new section modules here, in order

OUT = Path(__file__).parent / "output" / "eda_report.html"


def render(sections) -> str:
    nav = "".join(f'<a href="#{s.id}">{s.title}</a>' for s in sections)
    body = "".join(
        f'<section id="{s.id}"><h2>{s.title}</h2><p class="lede">{s.lede}</p>{"".join(s.blocks)}</section>'
        for s in sections
    )
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Helpdesk Agent EDA</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600&display=swap" rel="stylesheet">
<style>{theme.CSS}</style>
<script>{get_plotlyjs()}</script></head><body>
<header><div class="wrap"><h1>Where should the helpdesk agent <span>improve</span>?</h1>
<p>Exploratory analysis of 90 days of Lumenfold helpdesk conversations, checking LLM enrichment labels against the transcripts.</p></div></header>
<nav><div class="wrap">{nav}</div></nav>
<main>{body}</main>
<footer>Generated {dt.datetime.now():%Y-%m-%d %H:%M}</footer></body></html>"""


def main():
    sections = [m.build() for m in SECTIONS]
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(render(sections), encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size/1e6:.1f} MB)")


if __name__ == "__main__":
    main()
