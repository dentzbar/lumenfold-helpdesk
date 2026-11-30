"""Harmony brand theme: palette, Plotly template, HTML shell.

Palette taken from harmony.io CSS variables (2026-11).
"""
import plotly.graph_objects as go
import plotly.io as pio

# --- Harmony palette -------------------------------------------------------
PRIMARY = "#6560fd"       # --primary (violet)
PRIMARY_DARK = "#5551e1"  # --primary-dark
NAVY = "#191c28"          # --foreground
PLUM = "#2f2935"          # --secondary
LIME = "#cfff5e"          # accent
MUTED = "#f3f3ff"         # --muted (page tint)
MUTED_2 = "#d7e0f8"       # --muted alt
LAVENDER = "#c7c5ff"      # --muted-foreground (dark)
SLATE = "#66688f"         # --muted-foreground
RED = "#ff5f57"
AMBER = "#febc2e"
GREEN = "#28c840"

# Categorical order: brand first, then distinguishable supports.
SERIES = [PRIMARY, NAVY, "#9b98ff", SLATE, "#3fb8af", AMBER, RED, LAVENDER]

# Outcome colors, used consistently across every chart.
OUTCOME = {
    "resolved_by_harmony": PRIMARY,
    "escalated": AMBER,
    "unresolved": RED,
    "unknown": LAVENDER,
}

# Enrichment-version split, used on every distribution plot.
VERSION = {"1.1.0": NAVY, "2.0.0": PRIMARY}

FONT ="Poppins, 'Helvetica Neue', Arial, sans-serif"

pio.templates["harmony"] = go.layout.Template(
    layout=dict(
        font=dict(family=FONT, color=NAVY, size=13),
        colorway=SERIES,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        title=dict(font=dict(size=16, color=NAVY), x=0, xanchor="left"),
        xaxis=dict(gridcolor="#e7e6fd", linecolor=MUTED_2, zeroline=False, automargin=True),
        yaxis=dict(gridcolor="#e7e6fd", linecolor=MUTED_2, zeroline=False, automargin=True),
        legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, traceorder="normal"),
        margin=dict(l=40, r=24, t=30, b=30),
        hoverlabel=dict(bgcolor=NAVY, font=dict(color="#fff", family=FONT)),
    )
)
pio.templates.default = "harmony"

CSS = f"""
:root {{
  --primary:{PRIMARY}; --navy:{NAVY}; --plum:{PLUM}; --lime:{LIME};
  --muted:{MUTED}; --muted2:{MUTED_2}; --slate:{SLATE}; --card:#fff;
}}
* {{ box-sizing:border-box; }}
body {{ margin:0; font-family:{FONT}; color:var(--navy); background:var(--muted); line-height:1.55; }}
header {{ background:var(--navy); color:#fff; padding:48px 16px 40px; }}
header .wrap {{ max-width:1180px; margin:0 auto; }}
header h1 {{ margin:0 0 8px; font-size:clamp(26px,4vw,40px); font-weight:600; letter-spacing:-.02em; }}
header h1 span {{ color:var(--lime); }}
header p {{ margin:0; color:#c7c5ff; max-width:760px; }}
nav {{ position:sticky; top:0; z-index:5; background:#fff; border-bottom:1px solid var(--muted2); }}
nav .wrap {{ max-width:1180px; margin:0 auto; padding:10px 16px; display:flex; gap:8px; overflow-x:auto; }}
nav a {{ white-space:nowrap; text-decoration:none; color:var(--navy); font-size:13px; padding:6px 12px; border-radius:999px; background:var(--muted); }}
nav a:hover {{ background:var(--primary); color:#fff; }}
main {{ max-width:1180px; margin:0 auto; padding:24px 16px 80px; }}
section {{ margin-top:40px; }}
section > h2 {{ font-size:24px; font-weight:600; margin:0 0 4px; letter-spacing:-.01em; }}
section > .lede {{ color:var(--slate); margin:0 0 18px; max-width:820px; }}
.kpis {{ margin-bottom:16px; }}
.grid + .grid {{ margin-top:16px; }}
.grid {{ display:grid; gap:16px; grid-template-columns:repeat(auto-fit,minmax(min(100%,520px),1fr)); }}
.grid.compact {{ grid-template-columns:repeat(auto-fill,minmax(min(100%,340px),1fr)); gap:12px; }}
.grid.compact .card {{ padding:14px 16px; }}
.grid.compact .card h3 {{ font-size:14px; }}
.grid > .card:only-child {{ grid-column:1 / -1; }}
.card {{ background:var(--card); border-radius:16px; padding:20px; box-shadow:0 1px 2px rgba(25,28,40,.06),0 8px 24px rgba(101,96,253,.06); overflow-x:auto; }}
.card h3 {{ margin:0 0 6px; font-size:16px; font-weight:600; }}
.note {{ font-size:14px; color:var(--slate); margin:10px 0 0; }}
.note b {{ color:var(--navy); }}
.kpis {{ display:grid; gap:12px; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); }}
.kpi {{ background:#fff; border-radius:16px; padding:16px 18px; border-left:4px solid var(--primary); }}
.kpi .v {{ font-size:28px; font-weight:600; }}
.kpi .l {{ font-size:12px; color:var(--slate); text-transform:uppercase; letter-spacing:.06em; }}
.flag {{ background:var(--navy); color:#fff; border-radius:16px; padding:16px 20px; margin:12px 0; }}
.flag b {{ color:var(--lime); }}
table.t {{ border-collapse:collapse; width:100%; font-size:13px; }}
table.t th {{ text-align:left; background:var(--muted); padding:8px 10px; font-weight:600; }}
table.t td {{ padding:7px 10px; border-bottom:1px solid #eeeefa; vertical-align:top; }}
.tabs {{ background:var(--navy); position:sticky; top:0; z-index:6; }}
.tabs .wrap {{ max-width:1180px; margin:0 auto; padding:0 16px; display:flex; gap:4px; overflow-x:auto; }}
.tabs button {{ font:inherit; font-size:14px; font-weight:500; color:#c7c5ff; background:none; border:0; padding:12px 16px; cursor:pointer; border-bottom:3px solid transparent; white-space:nowrap; }}
.tabs button.on {{ color:#fff; border-bottom-color:var(--lime); }}
nav {{ top:46px; }}
.tab {{ display:none; }} .tab.on {{ display:block; }}
.stats {{ display:flex; flex-wrap:wrap; gap:6px; margin:6px 0 8px; font-size:12px; color:var(--slate); }}
.stats span {{ background:var(--muted); border-radius:999px; padding:3px 10px; }}
.stats b {{ color:var(--navy); font-weight:600; }}
code.col {{ font-size:11px; font-weight:400; color:var(--slate); background:var(--muted); padding:2px 6px; border-radius:6px; margin-left:4px; }}
.ic {{ width:18px; height:18px; flex:none; color:var(--primary); vertical-align:-3px; }}
.card h3 {{ display:flex; align-items:center; gap:8px; flex-wrap:wrap; }}
.card h3 .ic {{ width:30px; height:30px; padding:6px; border-radius:9px; background:var(--muted); }}
section > h2 {{ display:flex; align-items:center; gap:10px; }}
.ic-h2 {{ width:36px; height:36px; padding:7px; border-radius:11px; background:var(--primary); color:#fff; }}
.tabs button {{ display:inline-flex; align-items:center; gap:8px; }}
.tabs button .ic {{ color:inherit; width:16px; height:16px; }}
.tabs button.on .ic {{ color:var(--lime); }}
nav a {{ display:inline-flex; align-items:center; gap:6px; }}
nav a .ic {{ width:14px; height:14px; }}
nav a:hover .ic {{ color:#fff; }}
.brand {{ display:flex; align-items:center; gap:14px; margin-bottom:22px; color:#fff; }}
.brand .logo {{ height:28px; width:auto; }}
.brand .by {{ font-size:12px; color:#c7c5ff; border-left:1px solid #3a3d52; padding-left:14px; letter-spacing:.04em; }}
.sub {{ display:none; }} .sub.on {{ display:block; }}
nav .wrap {{ align-items:center; }}
.seg {{ display:flex; gap:4px; flex:none; align-self:stretch; }}
.subbtn {{ font:inherit; font-size:14px; font-weight:500; border:0; background:none; color:var(--slate); padding:12px 14px 9px; margin-bottom:-1px; cursor:pointer; display:inline-flex; align-items:center; gap:8px; white-space:nowrap; border-bottom:3px solid transparent; transition:color .15s, border-color .15s; }}
.subbtn .ic {{ color:inherit; width:16px; height:16px; }}
.subbtn:hover {{ color:var(--navy); border-bottom-color:var(--muted2); }}
.subbtn.on {{ color:var(--primary); font-weight:600; border-bottom-color:var(--primary); }}
.sub nav .wrap {{ padding-top:0; padding-bottom:0; }}
.sep {{ width:1px; height:22px; background:var(--muted2); flex:none; margin:0 4px; }}
.toc {{ margin-top:14px; padding:0 2px; }}
.toc-h {{ display:flex; align-items:center; gap:6px; font-weight:400; font-size:10.5px; color:#9a9bb5; margin-bottom:2px; }} .toc-h .ic {{ width:12px; height:12px; opacity:.5; }}
.toc ol {{ margin:0; padding:0; list-style:none; columns:2 260px; column-gap:24px; counter-reset:toc; }}
.toc li {{ counter-increment:toc; break-inside:avoid; }}
.toc a {{ display:flex; align-items:center; gap:7px; padding:1px 0; text-decoration:none; border-bottom:0; color:#8a8ba6; font-weight:400; font-size:11.5px; }}
.toc a::before {{ content:counter(toc, decimal-leading-zero); font-size:10px; color:#b4b5c8; width:14px; }}
.toc a:hover {{ color:var(--primary); }}
.toc a .ic {{ width:12px; height:12px; opacity:.45; filter:grayscale(1); }}
section {{ scroll-margin-top:110px; }}
.badge {{ display:inline-block; font-size:10px; font-weight:700; text-transform:uppercase; letter-spacing:.05em; padding:1px 6px; border-radius:6px; margin-right:8px; vertical-align:1px; }}
.badge.drop {{ background:#ff5f5722; color:#c0352e; }}
.badge.keep {{ background:var(--primary); color:#fff; }}
table.heat td {{ vertical-align:middle; }}
table.sortable th {{ cursor:pointer; user-select:none; }}
table.t th .ic {{ color:inherit; width:15px; height:15px; }}
table.sortable th:hover {{ color:var(--primary); }}
table.sortable th[data-dir="asc"]::after {{ content:" ▲"; color:var(--primary); }}
table.sortable th[data-dir="desc"]::after {{ content:" ▼"; color:var(--primary); }}
section.boxed {{ border:2px solid var(--primary); border-radius:22px; padding:26px 26px 30px; background:rgba(255,255,255,.55); margin-top:40px; }}
section.boxed > h2 {{ font-size:26px; }}
.chat {{ display:flex; flex-direction:column; gap:6px; font-size:13px; }}
.chat .m {{ padding:8px 12px; border-radius:12px; max-width:92%; line-height:1.45; }}
.chat .m b {{ display:block; font-size:10px; text-transform:uppercase; letter-spacing:.06em; margin-bottom:2px; opacity:.7; }}
.chat .employee {{ background:#f1f1f6; align-self:flex-start; }}
.chat .agent {{ background:#eeedff; align-self:flex-end; }}
.chat .it_operator {{ background:#fdf1d9; align-self:flex-end; }}
.chat .hl {{ background:var(--lime); padding:0 3px; border-radius:3px; }}
ul.tight {{ margin:6px 0 0; padding-left:18px; }} ul.tight li {{ margin:4px 0; }}
.story {{ display:flex; flex-direction:column; gap:14px; margin-top:4px; }}
.flow {{ display:flex; flex-wrap:wrap; align-items:center; gap:6px; padding:12px 14px; border-radius:14px; }}
.flow.today {{ background:#f4f4f8; }}
.flow.tomorrow {{ background:#f3ffd9; border:1px solid #d9f59a; }}
.flow .lbl {{ font-size:11px; font-weight:700; text-transform:uppercase; letter-spacing:.08em; color:var(--slate); width:78px; }}
.flow .step {{ display:inline-flex; align-items:center; gap:6px; background:#fff; border-radius:999px; padding:5px 12px; font-size:13px; box-shadow:0 1px 2px rgba(25,28,40,.08); }}
.flow .step.bad {{ background:#ffe3e1; color:#c0352e; font-weight:600; }}
.flow .step.good {{ background:var(--lime); font-weight:600; }}
.flow .em {{ font-size:16px; }}
.flow .arr {{ color:var(--slate); font-weight:700; }}
.tiles {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:12px; }}
.tile {{ position:relative; background:#fff; border:1px solid var(--muted2); border-radius:16px; padding:16px 16px 14px; }}
.tile .num {{ position:absolute; top:12px; right:14px; width:24px; height:24px; border-radius:50%; background:var(--primary); color:#fff; font-size:12px; font-weight:700; display:flex; align-items:center; justify-content:center; }}
.tile .big {{ font-size:28px; line-height:1; margin-bottom:8px; }}
.tile b {{ font-size:15px; }}
.tile p {{ margin:4px 0 8px; font-size:13px; color:var(--slate); }}
.tile .tag {{ font-size:10px; font-weight:700; text-transform:uppercase; letter-spacing:.05em; background:var(--muted); color:var(--primary); padding:2px 8px; border-radius:999px; }}
.prize {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:14px; align-items:center; background:var(--navy); color:#fff; border-radius:16px; padding:16px 20px; }}
.prize .pn {{ display:block; font-size:24px; font-weight:700; color:var(--lime); }}
.prize .pn.small {{ font-size:16px; display:inline; margin-left:8px; }}
.prize .pl {{ font-size:11px; text-transform:uppercase; letter-spacing:.06em; color:#c7c5ff; }}
.prize .bar {{ grid-column:1 / -1; display:flex; align-items:center; gap:12px; }}
.prize .track {{ flex:1; height:10px; background:#2f3346; border-radius:999px; overflow:hidden; }}
.prize .fill {{ height:100%; background:var(--lime); border-radius:999px; }}
.plan-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr)); gap:14px; }}
.plan-col {{ position:relative; background:#fff; border:1px solid var(--muted2); border-radius:16px; padding:16px 16px 14px; display:flex; flex-direction:column; gap:10px; }}
.plan-h {{ display:flex; align-items:center; gap:10px; font-size:16px; }}
.plan-h .num {{ width:26px; height:26px; border-radius:50%; background:var(--primary); color:#fff; font-size:13px; font-weight:700; display:flex; align-items:center; justify-content:center; flex:none; }}
ul.plan {{ list-style:none; margin:0; padding:0; display:flex; flex-direction:column; gap:9px; font-size:13px; line-height:1.45; }}
ul.plan li {{ display:flex; gap:9px; }}
ul.plan .em {{ font-size:16px; flex:none; width:22px; text-align:center; }}
.plan-col > .tag {{ align-self:flex-start; margin-top:auto; font-size:10px; font-weight:700; text-transform:uppercase; letter-spacing:.05em; background:var(--muted); color:var(--primary); padding:2px 8px; border-radius:999px; }}
table.mini {{ font-size:12px; }} table.mini td, table.mini th {{ padding:6px 8px; }}
table.mini .sub {{ display:block; color:var(--slate); font-size:11px; font-weight:400; }}
.impact {{ display:flex; flex-direction:column; background:var(--navy); border-radius:12px; padding:6px 14px 8px; }}
.impact::before {{ content:"Expected impact"; font-size:10px; text-transform:uppercase; letter-spacing:.08em; color:#c7c5ff; padding:6px 0 4px; }}
.impact > div {{ display:flex; justify-content:space-between; align-items:baseline; gap:14px; padding:8px 0; border-top:1px solid rgba(255,255,255,.14); }}
.impact .pl {{ order:0; font-size:12.5px; color:#e6e5ff; line-height:1.35; }}
.impact .pn {{ order:1; font-size:16px; font-weight:700; color:var(--lime); white-space:nowrap; text-align:right; }}
a {{ color:var(--primary); font-weight:600; text-decoration:none; border-bottom:1px solid currentColor; }}
.flag a {{ color:var(--lime); }}
.by b {{ color:#fff; font-weight:600; }} .by a {{ color:inherit; font-weight:400; }}
.who {{ display:flex; gap:10px; align-items:flex-start; background:#fff; border:1px solid var(--muted2, #e4e4f4); border-radius:12px; padding:10px 14px; margin:4px 0 14px; font-size:14px; }}
.who .em {{ font-size:18px; }} .who .sub2 {{ display:block; color:var(--slate); font-size:12px; margin-top:2px; }}
.loop {{ list-style:none; padding:0; margin:6px 0; display:grid; grid-template-columns:repeat(8,1fr); gap:18px; }}
.loop li {{ position:relative; display:flex; flex-direction:column; align-items:center; text-align:center; gap:5px; padding:12px 4px; border-radius:12px; background:#f6f6fb; border:2px solid transparent; font-size:12.5px; }}
.loop li.on {{ background:#fff; border-color:var(--primary); }}
.loop li:not(:last-child)::after {{ content:"→"; position:absolute; right:-17px; top:38%; color:var(--primary); font-weight:700; }}
.lp-e {{ font-size:22px; }} .lp-w {{ font-size:11px; border-radius:999px; padding:1px 8px; background:#ececf6; }}
.lp-w.LLM {{ background:var(--primary); color:#fff; }} .lp-w.human {{ background:var(--lime); color:var(--navy); }}
.md {{ font-size:14.5px; line-height:1.6; max-width:900px; }} .md h4 {{ margin:22px 0 6px; font-size:16px; }} .md table.t {{ margin:10px 0; }} .md li {{ margin:5px 0; }}
.tl-strip {{ display:grid; grid-template-columns:repeat(5,1fr); gap:10px; margin:10px 0; }}
.tl {{ background:#fff; border-radius:14px; padding:12px; display:flex; flex-direction:column; align-items:center; text-align:center; }} .tl span {{ font-size:24px; }} .tl small {{ color:var(--slate); }}
.tl-cols {{ display:grid; grid-template-columns:repeat(3,1fr); gap:12px; margin:12px 0; }} .tl-col {{ background:#fff; border-radius:14px; padding:14px 18px; border-top:4px solid var(--primary); }} .tl-col h4 {{ margin:0 0 6px; }} .tl-col ul {{ margin:0; padding-left:18px; font-size:13.5px; }}
@media (max-width:900px) {{ .loop {{ grid-template-columns:repeat(2,1fr); }} .loop li::after {{ display:none; }} .tl-strip, .tl-cols {{ grid-template-columns:1fr; }} }}
.ov-flow {{ display:grid; grid-template-columns:1fr 28px 1fr 28px 1fr 28px 1fr; align-items:stretch; gap:6px; margin-top:6px; }}
.ov-step {{ background:#fff; border-radius:16px; padding:16px; box-shadow:0 1px 3px rgba(25,28,40,.08); display:flex; flex-direction:column; gap:8px; }}
.ov-top {{ display:flex; justify-content:space-between; align-items:center; }}
.ov-ic {{ display:inline-flex; background:var(--primary); color:#fff; border-radius:10px; padding:7px; }} .ov-ic svg {{ width:22px; height:22px; stroke:#fff; }}
.ov-n {{ font-size:28px; font-weight:600; color:var(--muted2, #d7e0f8); }}
.ov-name {{ font-size:17px; font-weight:600; }} .ov-q {{ color:var(--slate); font-style:italic; font-size:13px; }}
.ov-res {{ font-size:13px; margin:auto 0 0; }}
.ov-arr {{ display:flex; align-items:center; justify-content:center; font-size:22px; color:var(--primary); font-weight:700; }}
.chips {{ display:flex; flex-wrap:wrap; gap:4px; }} .chip {{ display:inline-block; font-size:11px; background:var(--tint, #f3f3ff); color:var(--primary); border-radius:999px; padding:2px 8px; font-weight:600; }}
.chip.dark {{ background:var(--navy); color:var(--lime); }}
.ov-rules {{ display:flex; flex-wrap:wrap; gap:8px 18px; margin-top:14px; font-size:13px; background:#fff; border-radius:12px; padding:10px 14px; }}
.ov-cards {{ display:grid; grid-template-columns:repeat(3,1fr); gap:14px; }}
.ov-card {{ background:#fff; border-radius:16px; padding:16px; box-shadow:0 1px 3px rgba(25,28,40,.08); display:flex; flex-direction:column; gap:8px; }}
.ov-card-h {{ display:flex; gap:8px; align-items:center; font-size:15px; border-bottom:1px solid #ececf6; padding-bottom:8px; }}
.ov-kv {{ display:grid; grid-template-columns:104px 1fr; gap:8px; font-size:13px; }} .ov-kv > span {{ color:var(--slate); }} .ov-kv b {{ font-weight:500; }}
.ov-imp {{ display:flex; justify-content:space-between; align-items:baseline; background:var(--navy); border-radius:10px; padding:8px 12px; }}
.ov-imp span {{ color:#e6e5ff; font-size:12px; }} .ov-imp b {{ color:var(--lime); font-size:16px; }}
.ov-dont {{ display:grid; grid-template-columns:1fr 1fr; gap:14px; }}
.ov-d {{ display:flex; gap:12px; background:#fff; border-radius:14px; padding:14px; box-shadow:0 1px 3px rgba(25,28,40,.08); }} .ov-d p {{ margin:4px 0 0; font-size:13px; color:var(--slate); }}
@media (max-width:900px) {{ .ov-flow {{ grid-template-columns:1fr; }} .ov-arr {{ transform:rotate(90deg); }} .ov-cards, .ov-dont {{ grid-template-columns:1fr; }} }}
footer {{ text-align:center; color:var(--slate); font-size:12px; padding:24px 16px; }}
"""
