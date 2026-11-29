"""Assemble every EDA tab into one self-contained HTML report.

Run:  .venv/bin/python EDA/build_report.py
Out:  EDA/output/eda_report.html
"""
import datetime as dt
import sys
from pathlib import Path

from plotly.offline import get_plotlyjs

sys.path.insert(0, str(Path(__file__).parent))
import theme  # noqa: E402  (registers Plotly template)
from icons import favicon, icon, logo  # noqa: E402
import s00_data_integrity  # noqa: E402
import s01_distributions  # noqa: E402
import s02_version_bias  # noqa: E402

# (tab id, tab label, Lucide icon, section modules). Each module's build() returns a Section or a list of Sections.
TABS = [
    ("eda", "EDA · Distributions", "chart-column", [s01_distributions]),
    ("checks", "Data checks", "shield-check", [s00_data_integrity, s02_version_bias]),
]

OUT = Path(__file__).parent / "output" / "eda_report.html"

JS = """
document.querySelectorAll('.tabs button').forEach(b => b.onclick = () => {
  document.querySelectorAll('.tabs button,.tab').forEach(e => e.classList.remove('on'));
  b.classList.add('on'); document.getElementById(b.dataset.t).classList.add('on');
  document.querySelectorAll('#' + b.dataset.t + ' .js-plotly-plot').forEach(p => Plotly.Plots.resize(p));
  window.scrollTo(0, 0); history.replaceState(null, '', '#' + b.dataset.t);
});
const h = location.hash.slice(1), b0 = document.querySelector('.tabs button[data-t="' + h + '"]');
if (b0) b0.click();
"""


def _sections(modules):
    out = []
    for m in modules:
        r = m.build()
        out.extend(r if isinstance(r, list) else [r])
    return out


def render(tabs) -> str:
    buttons, panes = "", ""
    for i, (tid, label, ic, sections) in enumerate(tabs):
        on = " on" if i == 0 else ""
        buttons += f'<button class="{on.strip()}" data-t="{tid}">{icon(ic)}{label}</button>'
        nav = "".join(f'<a href="#{s.id}">{icon(s.icon)}{s.title}</a>' for s in sections)
        body = "".join(
            f'<section id="{s.id}"><h2>{icon(s.icon, "ic ic-h2")}{s.title}</h2>'
            + (f'<p class="lede">{s.lede}</p>' if s.lede else "") + "".join(s.blocks) + "</section>"
            for s in sections
        )
        panes += f'<div class="tab{on}" id="{tid}"><nav><div class="wrap">{nav}</div></nav><main>{body}</main></div>'
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Helpdesk Agent EDA</title>
<link rel="icon" type="image/png" href="{favicon()}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600&display=swap" rel="stylesheet">
<style>{theme.CSS}</style>
<script>{get_plotlyjs()}</script></head><body>
<header><div class="wrap"><div class="brand">{logo()}<span class="by">helpdesk agent · take-home analysis</span></div><h1>Where should the helpdesk agent <span>improve</span>?</h1>
<p>Exploratory analysis of 90 days of Lumenfold helpdesk conversations, checking LLM enrichment labels against the transcripts.</p></div></header>
<div class="tabs"><div class="wrap">{buttons}</div></div>
{panes}
<footer>Generated {dt.datetime.now():%Y-%m-%d %H:%M}</footer>
<script>{JS}</script></body></html>"""


def main():
    tabs = [(tid, label, ic, _sections(mods)) for tid, label, ic, mods in TABS]
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(render(tabs), encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size/1e6:.1f} MB)")


if __name__ == "__main__":
    main()
