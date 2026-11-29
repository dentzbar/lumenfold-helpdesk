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

FONT = "Poppins, 'Helvetica Neue', Arial, sans-serif"

pio.templates["harmony"] = go.layout.Template(
    layout=dict(
        font=dict(family=FONT, color=NAVY, size=13),
        colorway=SERIES,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        title=dict(font=dict(size=16, color=NAVY), x=0, xanchor="left"),
        xaxis=dict(gridcolor="#e7e6fd", linecolor=MUTED_2, zeroline=False),
        yaxis=dict(gridcolor="#e7e6fd", linecolor=MUTED_2, zeroline=False),
        legend=dict(orientation="h", y=-0.18, x=0),
        margin=dict(l=10, r=10, t=50, b=10),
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
.grid {{ display:grid; gap:16px; grid-template-columns:repeat(auto-fit,minmax(min(100%,520px),1fr)); }}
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
footer {{ text-align:center; color:var(--slate); font-size:12px; padding:24px 16px; }}
"""
