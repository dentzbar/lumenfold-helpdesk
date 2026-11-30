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
import s03_normalization  # noqa: E402
import s04_silver  # noqa: E402
import s05_insights  # noqa: E402
import s06_focus_vpn  # noqa: E402
import s07_focus_printing  # noqa: E402
import s08_focus_password  # noqa: E402
import s09_slack_incident  # noqa: E402
import s10_dont_act  # noqa: E402
import s11_overview  # noqa: E402
import s12_method  # noqa: E402
import s13_docs  # noqa: E402
from common import write_normalized  # noqa: E402

# (tab id, label, Lucide icon, sub-tabs). Each sub-tab = (sub id, label, icon, section modules).
# Each module's build() returns a Section or a list of Sections.
TABS = [
    ("overview", "Overview", "compass", [
        ("main", "Overview", "compass", [s11_overview]),
    ]),
    ("processing", "Data Processing", "shield-check", [
        ("bronze", "Bronze (raw data)", "table", [s01_distributions]),
        ("bias", "Integrity & bias", "scale", [s00_data_integrity, s02_version_bias]),
        ("norm", "Normalization", "wand-sparkles", [s03_normalization]),
        ("silver", "Silver", "layers", [s04_silver]),
        ("method", "Method & label trust", "list-checks", [s12_method]),
    ]),
    ("insights", "Insights", "lightbulb", [
        ("freq", "Frequency vs failure", "crosshair", [s05_insights]),
        ("slack", "Slack incident", "activity", [s09_slack_incident]),
        ("dontact", "Don't act", "circle-slash", [s10_dont_act]),
    ]),
    ("focus", "Top 3 opportunities", "target", [
        ("vpn", "1 · VPN", "network", [s06_focus_vpn]),
        ("printing", "2 · Printing", "printer", [s07_focus_printing]),
        ("password", "3 · Password reset", "key-round", [s08_focus_password]),
    ]),
    ("process", "Continuous process", "refresh-cw", [
        ("detect", "1 · Detect & validate", "search", [s13_docs.detect]),
        ("review", "2 · LLM vs human", "users", [s13_docs.review]),
        ("measure", "3 · Measure impact", "ruler", [s13_docs.measure]),
    ]),
    ("tools", "Tools", "wrench", [
        ("main", "Tools", "wrench", [s13_docs.tools]),
    ]),
]

OUT = Path(__file__).parent / "output" / "eda_report.html"

JS = """
function resize(el) { el.querySelectorAll('.js-plotly-plot').forEach(p => Plotly.Plots.resize(p)); }
function openTab(t, sub) {
  document.querySelectorAll('.tabs button,.tab').forEach(e => e.classList.remove('on'));
  const b = document.querySelector('.tabs button[data-t="' + t + '"]'); if (!b) return;
  b.classList.add('on'); const pane = document.getElementById(t); pane.classList.add('on');
  const subs = pane.querySelectorAll('.sub');
  if (subs.length) {
    const target = (sub && document.getElementById(t + '-' + sub)) || subs[0];
    subs.forEach(x => x.classList.toggle('on', x === target));
    sub = target.id.slice(t.length + 1);
  }
  resize(pane); window.scrollTo(0, 0);
  history.replaceState(null, '', '#' + t + (subs.length ? '/' + sub : ''));
}
document.querySelectorAll('.tabs button').forEach(b => b.onclick = () => openTab(b.dataset.t));
document.querySelectorAll('.subbtn').forEach(b => b.onclick = () => openTab(b.dataset.t, b.dataset.s));
const [h0, h1] = location.hash.slice(1).split('/'); if (h0 && document.getElementById(h0)?.classList.contains('tab')) openTab(h0, h1);
window.addEventListener('hashchange', () => { const [a, b] = location.hash.slice(1).split('/'); const p = a && document.getElementById(a); if (p && p.classList.contains('tab')) openTab(a, b); });
document.querySelectorAll('table.sortable').forEach(tb => tb.querySelectorAll('th').forEach((th, i) => {
  th.onclick = () => {
    const body = tb.tBodies[0], rows = [...body.rows];
    const asc = th.dataset.dir !== 'asc'; tb.querySelectorAll('th').forEach(h => { delete h.dataset.dir; });
    th.dataset.dir = asc ? 'asc' : 'desc';
    const val = r => { const c = r.cells[i], v = c.dataset.v ?? c.textContent; const n = parseFloat(v); return isNaN(n) ? v : n; };
    rows.sort((a, b) => { const x = val(a), y = val(b); const o = x > y ? 1 : x < y ? -1 : 0; return asc ? o : -o; });
    rows.forEach(r => body.appendChild(r));
  };
}));
"""


def _sections(modules):
    out = []
    for m in modules:
        r = m.build()
        out.extend(r if isinstance(r, list) else [r])
    return out


NO_TOC = {"focus", "process", "tools"}  # tabs whose sub-tabs hold a single section: no Contents list


def _toc(sections) -> str:
    items = "".join(f'<li><a href="#{s.id}">{icon(s.icon)}<span>{s.title}</span></a></li>' for s in sections)
    return f'<div class="toc"><div class="toc-h">{icon("list-ordered")}Contents</div><ol>{items}</ol></div>'


BOXED = ' class="boxed"'


def _body(sections) -> str:
    return "".join(
        f'<section id="{s.id}"{BOXED if s.boxed else ""}><h2>{icon(s.icon, "ic ic-h2")}{s.title}</h2>'
        + (f'<p class="lede">{s.lede}</p>' if s.lede else "") + "".join(s.blocks) + "</section>"
        for s in sections
    )


def render(tabs) -> str:
    buttons, panes = "", ""
    for i, (tid, label, ic, subs) in enumerate(tabs):
        on = " on" if i == 0 else ""
        buttons += f'<button class="{on.strip()}" data-t="{tid}">{icon(ic)}{label}</button>'
        inner = ""
        for j, (sid, slab, sic, sections) in enumerate(subs):
            seg = "".join(f'<button class="subbtn{" on" if k == j else ""}" data-t="{tid}" data-s="{x[0]}">'
                          f'{icon(x[2])}{x[1]}</button>' for k, x in enumerate(subs))
            nav = f'<nav><div class="wrap"><div class="seg">{seg}</div></div></nav>' if len(subs) > 1 else ""
            inner += (f'<div class="sub{" on" if j == 0 else ""}" id="{tid}-{sid}">'
                      f'{nav}'
                      f'<main>{"" if tid in NO_TOC else _toc(sections)}{_body(sections)}</main></div>')
        panes += f'<div class="tab{on}" id="{tid}">{inner}</div>'
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Helpdesk Agent EDA</title>
<link rel="icon" type="image/png" href="{favicon()}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600&display=swap" rel="stylesheet">
<style>{theme.CSS}</style>
<script>{get_plotlyjs()}</script></head><body>
<header><div class="wrap"><div class="brand">{logo()}<span class="by">Take-home analysis by <b>Iftach Danciger</b> · <a href="mailto:dentzbar@gmail.com">dentzbar@gmail.com</a> · prepared for Harmony</span></div><h1>Where should the helpdesk agent <span>improve</span>?</h1>
<p>Exploratory analysis of 90 days of Lumenfold helpdesk conversations, checking LLM enrichment labels against the transcripts.</p></div></header>
<div class="tabs"><div class="wrap">{buttons}</div></div>
{panes}
<footer>Generated {dt.datetime.now():%Y-%m-%d %H:%M}</footer>
<script>{JS}</script></body></html>"""


def main():
    print(f"wrote {write_normalized()}")
    tabs = [(tid, label, ic, [(sid, sl, si, _sections(m)) for sid, sl, si, m in subs])
            for tid, label, ic, subs in TABS]
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(render(tabs), encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size/1e6:.1f} MB)")


if __name__ == "__main__":
    main()
