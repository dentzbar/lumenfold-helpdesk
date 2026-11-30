"""Insights › Frequency vs failure: how common each issue is vs how often it ends badly.

Bad outcome (system facts only, no LLM labels) = human_takeover OR reopened_within_7d OR thumbs_down.
One point per sub_category_norm; the Slack incident is split out as its own point.
"""
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from common import Section, card, flag, grid, fig_html, load_norm, table
from icons import icon
from s02_version_bias import _wilson
from theme import AMBER, LAVENDER, NAVY, PRIMARY, RED, SLATE

INCIDENT = "messaging · Slack incident"
CAT_COL = {
    "Identity & Authentication": PRIMARY, "Application Access": NAVY, "Network & VPN": "#3fb8af",
    "Hardware & Peripherals": AMBER, "Collaboration Tools": "#9b98ff", "Software & Licensing": RED,
    "Other": SLATE, "Invalid Request": "#b8b7cc",
}

# metric id -> (label, numerator column, denominator column or None = all rows)
METRICS = {
    "bad": ("Bad outcome (takeover, reopen or 👎)", "bad", None),
    "takeover": ("Human takeover", "human_takeover", None),
    "reopen": ("Reopened within 7 days", "reopened_within_7d", None),
    "thumbs": ("Thumbs down (of rated)", "thumbs_down", "rated"),
    "neg": ("Negative sentiment (LLM, reference)", "neg", None),
}


# label placement per point (avoids overlaps in the crowded n≈20–30 band)
TEXTPOS = {
    "password_reset": "top center", "application_access": "bottom center", "vpn": "top center",
    "complaint": "bottom center", "license_request": "bottom center", INCIDENT: "middle right",
    "mfa": "top center", "printing": "middle right", "mailbox_access": "middle right",
    "messaging": "middle right", "other": "top right", "device_issue": "bottom right",
    "hardware_request": "middle left", "distribution_list": "middle right", "sso_login": "top right",
    "software_install": "bottom left", "account_lockout": "middle right",
}


def _frame() -> pd.DataFrame:
    d = load_norm()
    d["thumbs_down"] = d.feedback_rating.eq("thumbs_down")
    d["rated"] = d.feedback_rating.isin(["thumbs_up", "thumbs_down"])
    d["bad"] = d.human_takeover | d.reopened_within_7d | d.thumbs_down
    d["neg"] = d.sentiment.eq("negative")
    d["agent_res"] = d.resolution.eq("resolved_by_harmony")
    d["point"] = np.where(d.is_incident, INCIDENT, d.sub_category_norm)
    return d


def _points(d: pd.DataFrame) -> pd.DataFrame:
    g = d.groupby("point").agg(
        category=("category_norm", "first"), n=("conversation_id", "size"),
        bad=("bad", "sum"), human_takeover=("human_takeover", "sum"), reopened_within_7d=("reopened_within_7d", "sum"),
        thumbs_down=("thumbs_down", "sum"), rated=("rated", "sum"), neg=("neg", "sum"),
        agent_res=("agent_res", "mean")).reset_index()
    return g


def _rate(g, num, den):
    n = g[den] if den else g["n"]
    with np.errstate(invalid="ignore", divide="ignore"):
        p = g[num] / n
        lo, hi = _wilson(g[num], n.replace(0, np.nan))
    return p, p - lo, hi - p, n


def _overall(d, num, den) -> float:
    return float(d[num].sum() / (d[den].sum() if den else len(d)))


def _guides(xmed, yref, label):
    shapes = [dict(type="line", xref="x", yref="y", x0=xmed, x1=xmed, y0=0, y1=1, line=dict(dash="dot", color=SLATE, width=1)),
              dict(type="line", xref="paper", yref="y", x0=0, x1=1, y0=yref, y1=yref,
                   line=dict(dash="dot", color=SLATE, width=1))]
    ann = [dict(xref="paper", yref="paper", x=0.995, y=0.995, xanchor="right", yanchor="top", showarrow=False,
                text="<b>frequent & failing → focus</b>", font=dict(color=RED, size=12)),
           dict(xref="paper", yref="paper", x=0.995, y=0.01, xanchor="right", yanchor="bottom", showarrow=False,
                text="frequent & handled well", font=dict(color=SLATE, size=11)),
           dict(xref="paper", yref="paper", x=0.005, y=0.995, xanchor="left", yanchor="top", showarrow=False,
                text="rare but failing", font=dict(color=SLATE, size=11)),
           dict(xref="paper", yref="y", x=0.005, y=yref, xanchor="left", yanchor="bottom", showarrow=False,
                text=f"overall {label} {yref:.0%}", font=dict(color=SLATE, size=10)),
           dict(xref="x", yref="paper", x=np.log10(xmed), y=0.01, xanchor="left", yanchor="bottom", showarrow=False,
                text=f" median n = {xmed:.0f}", font=dict(color=SLATE, size=10))]
    return shapes, ann


def figure(d: pd.DataFrame) -> go.Figure:
    g = _points(d)
    xmed = float(g.loc[g.point != INCIDENT, "n"].median())
    groups = [(cat, g[(g.category == cat) & (g.point != INCIDENT)]) for cat in CAT_COL] + [("Slack incident (one-off)", g[g.point == INCIDENT])]
    groups = [(k, x) for k, x in groups if len(x)]

    rates = {m: [_rate(x, num, den) for _, x in groups] for m, (_, num, den) in METRICS.items()}
    comp = lambda x, c: (x[c] / x.n).map("{:.0%}".format)
    fig = go.Figure()
    for i, (name, x) in enumerate(groups):
        p, em, ep, _ = rates["bad"][i]
        incident = name.startswith("Slack")
        venting = name == "Invalid Request"
        col = CAT_COL.get(x.category.iat[0], PRIMARY)
        fig.add_scatter(
            x=x.n, y=p, mode="markers+text", name=name, text=x.point, textposition=[TEXTPOS.get(p, "top center") for p in x.point],
            textfont=dict(size=11, color=NAVY), cliponaxis=False,
            error_y=dict(type="data", symmetric=False, array=ep, arrayminus=em, color=col, thickness=1, width=0),
            marker=dict(size=15 if incident else 13, color="white" if venting else col,
                        symbol="diamond" if incident else "circle", line=dict(width=2, color=col),
                        opacity=0.95),
            customdata=np.c_[x.category, comp(x, "human_takeover"), comp(x, "reopened_within_7d"),
                             x.thumbs_down.astype(int).astype(str) + "/" + x.rated.astype(int).astype(str),
                             comp(x, "neg"), x.agent_res.map("{:.0%}".format)],
            hovertemplate="<b>%{text}</b> · %{customdata[0]}<br>n=%{x} · <b>%{y:.0%}</b><br>"
                          "takeover %{customdata[1]} · reopen %{customdata[2]} · 👎 %{customdata[3]}<br>"
                          "negative sentiment %{customdata[4]} · LLM resolved_by_harmony %{customdata[5]}<extra></extra>")

    buttons = []
    for m, (label, num, den) in METRICS.items():
        yref = _overall(d, num, den)
        shapes, ann = _guides(xmed, yref, label.split(" (")[0].lower())
        buttons.append(dict(label=label, method="update", args=[
            {"y": [r[0].tolist() for r in rates[m]],
             "error_y": [dict(type="data", symmetric=False, array=r[2].tolist(), arrayminus=r[1].tolist(),
                              color=CAT_COL.get(x.category.iat[0], PRIMARY), thickness=1, width=0)
                         for r, (_, x) in zip(rates[m], groups)]},
            {"shapes": shapes, "annotations": ann, "yaxis.title.text": label.replace(" 👎", "")}]))
    shapes, ann = _guides(xmed, _overall(d, "bad", None), "bad outcome")
    fig.update_layout(
        shapes=shapes, annotations=ann,
        updatemenus=[dict(buttons=buttons, direction="down", x=0, xanchor="left", y=1.13, yanchor="top",
                          bgcolor="white", bordercolor=LAVENDER, font=dict(size=12))],
        legend=dict(orientation="v", x=1.01, y=1, yanchor="top", xanchor="left", title_text="category"),
        margin=dict(t=70, r=10))
    fig.update_xaxes(title_text="conversations in 90 days (log scale)", type="log",
                     range=[np.log10(5), np.log10(260)], tickvals=[5, 10, 20, 50, 100, 200])
    fig.update_yaxes(title_text="Bad outcome rate", tickformat=".0%", range=[0, 1.05])
    return fig



# ======================================================================== metric anatomy + focus
KEEP = ["human_takeover", "reopened_within_7d"]
DROP = ["thumbs_down", "neg"]


def _base(d: pd.DataFrame) -> pd.DataFrame:
    return d[~d.is_incident].copy()


def _fields_table(x: pd.DataFrame) -> str:
    g = x.groupby("sub_category_norm").agg(
        bad=("bad", "mean"), human_takeover=("human_takeover", "mean"),
        reopened_within_7d=("reopened_within_7d", "mean"), neg=("neg", "mean"),
        td=("thumbs_down", "sum"), rated=("rated", "sum"))
    g["thumbs_down"] = g.td / g.rated.replace(0, np.nan)
    design = (x.human_takeover & (x.act_approval | x.resolver.eq("IT"))).sum() / x.human_takeover.sum()
    info = {
        "human_takeover": ("human_takeover", f"The agent couldn't finish it and a human took over. Partly by design: "
                                             f"{design:.0%} of takeovers have an approval step or an IT resolver."),
        "reopened_within_7d": ("reopened_within_7d", "The agent 'resolved' it but the fix didn't stick: the hidden failure. "
                                                     "Nearly independent of takeover."),
        "thumbs_down": ("thumbs down", f"Too sparse ({int(x.rated.sum())} ratings in total). Kept as supporting evidence only."),
        "neg": ("negative sentiment (LLM)", "Not related to bad outcomes, so it doesn't measure performance."),
    }
    rows = ""
    for c in KEEP + DROP:
        r_row = x[[c, "bad"]].astype(int).corr().iloc[0, 1]
        r_sub = g[[c, "bad"]].corr().iloc[0, 1]
        name, txt = info[c]
        if c in KEEP:
            style, badge = ' style="background:#eeedff"', '<span class="badge keep">focus</span>'
        else:
            style, badge = ' style="color:#9a9bb5"', '<span class="badge drop">drop</span>'
        rows += (f"<tr{style}><td>{badge}<b>{name}</b></td><td>{r_row:.2f}</td><td>{r_sub:.2f}</td>"
                 f"<td>{txt}</td></tr>")
    return ('<table class="t"><thead><tr><th>field</th><th>corr. with bad<br>(per conversation)</th>'
            '<th>corr. with bad<br>(per sub-category)</th><th>what it means</th></tr></thead>'
            f"<tbody>{rows}</tbody></table>")


def _heat(v: float, vmax: float, rgb: str) -> str:
    a = 0.08 + 0.82 * (v / vmax if vmax else 0)
    fg = "#fff" if a > 0.55 else "#191c28"
    return f'background:rgba({rgb},{a:.2f});color:{fg}'


# One palette for the two lenses, used in the table, the Sankeys and the text:
# takeover = violet (Harmony primary), reopen = amber, any/both = navy (combined), neither = light grey.
TK_RGB, RO_RGB, ANY_RGB = "101,96,253", "232,163,23", "25,28,40"
OUTCOME4 = {"takeover only": TK_RGB, "reopen only": RO_RGB, "both": ANY_RGB, "neither": "205,205,220"}


def _outcome4(x: pd.DataFrame) -> pd.Series:
    t, r = x.human_takeover, x.reopened_within_7d
    return pd.Series(np.select([t & r, t & ~r, ~t & r], ["both", "takeover only", "reopen only"], "neither"),
                     index=x.index)


CONC = 0.30  # peak-week share above this = concentrated in time


def _spark(counts: np.ndarray, rgb: str, w: int = 104, h: int = 26) -> str:
    """Inline SVG weekly bar sparkline, scaled to the row's own max."""
    n, mx = len(counts), max(counts.max(), 1)
    bw = w / n
    bars = "".join(
        f"<rect x='{i * bw + 0.5:.1f}' y='{h - max(1.5, c / mx * h):.1f}' width='{bw - 1.5:.1f}' "
        f"height='{max(1.5, c / mx * h):.1f}' rx='1' fill='rgb({rgb})' fill-opacity='{0.35 if c < mx else 1}'/>"
        for i, c in enumerate(counts))
    return f"<svg width='{w}' height='{h}' style='vertical-align:middle'>{bars}</svg>"


def _time_cell(f: pd.DataFrame, weeks: pd.PeriodIndex, rgb: str) -> tuple:
    c = f.created_at.dt.to_period("W").value_counts().reindex(weeks, fill_value=0).to_numpy()
    peak = c.max() / max(c.sum(), 1)
    badge = '<span class="badge drop" style="margin:0 0 0 6px">concentrated</span>' if peak > CONC else ""
    html = (f"<td data-v='{peak:.4f}' style='white-space:nowrap'>{_spark(c, rgb)}"
            f"<span style='font-size:12px;margin-left:8px'><b>{peak:.0%}</b> peak wk · {(c > 0).sum()}/{len(c)} wks</span>"
            f"{badge}</td>")
    return html, peak


TURN_MIN, TURN_MAX = 2, 9


def _turns_cell(t: pd.Series, overall: float, w: int = 104, h: int = 26) -> str:
    """Mini histogram of turn_count on a shared 2–9 scale; solid line = row mean, dashed = overall mean."""
    vals = np.arange(TURN_MIN, TURN_MAX + 1)
    c = t.value_counts().reindex(vals, fill_value=0).to_numpy()
    share = c / max(c.sum(), 1)
    mx = max(share.max(), 1e-9)
    bw = w / len(vals)
    xpos = lambda v: (v - TURN_MIN + 0.5) * bw
    bars = "".join(f"<rect x='{i * bw + 0.5:.1f}' y='{h - max(1, s / mx * h):.1f}' width='{bw - 1.5:.1f}' "
                   f"height='{max(1, s / mx * h):.1f}' rx='1' fill='#c7c5ff'/>" for i, s in enumerate(share))
    m = t.mean()
    lines = (f"<line x1='{xpos(overall):.1f}' x2='{xpos(overall):.1f}' y1='0' y2='{h}' stroke='#66688f' "
             f"stroke-width='1' stroke-dasharray='2,2'/>"
             f"<line x1='{xpos(m):.1f}' x2='{xpos(m):.1f}' y1='0' y2='{h}' stroke='#191c28' stroke-width='2'/>")
    svg = f"<svg width='{w}' height='{h}' style='vertical-align:middle'>{bars}{lines}</svg>"
    return (f"<td data-v='{m:.3f}' style='white-space:nowrap'>{svg}"
            f"<span style='font-size:12px;margin-left:8px'>avg <b>{m:.1f}</b> turns</span></td>")


def focus_table(x: pd.DataFrame) -> tuple:
    """Per sub-category: takeover, reopen, both, any (OR). Heat by count; default sort = any count."""
    x = x[x.sub_category_norm.ne("complaint")].copy()
    x["both"] = x.human_takeover & x.reopened_within_7d
    x["any"] = x.human_takeover | x.reopened_within_7d
    g = x.groupby("sub_category_norm").agg(
        category=("category_norm", "first"), n=("any", "size"), tk=("human_takeover", "sum"),
        ro=("reopened_within_7d", "sum"), both=("both", "sum"), any=("any", "sum"))
    g = g.sort_values(["any", "n"], ascending=False)
    cols = [("tk", "takeover", TK_RGB, "user-check"), ("ro", "reopened 7d", RO_RGB, "rotate-ccw"),
            ("any", "any (OR)", ANY_RGB, "triangle-alert")]
    weeks = pd.period_range(x.created_at.min(), x.created_at.max(), freq="W")
    overall_turns = x.turn_count.mean()
    rows = ""
    for i, (sub, r) in enumerate(g.iterrows(), 1):
        tcell, g.loc[sub, "peak_week"] = _time_cell(x[(x.sub_category_norm == sub) & x["any"]], weeks, ANY_RGB)
        cells = "".join(
            f"<td data-v='{r[c]}' style='{_heat(r[c], g[c].max(), rgb)}'><b>{int(r[c])}</b> · {r[c] / r.n:.0%}</td>"
            for c, _, rgb, _ic in cols)
        rows += (f"<tr><td data-v='{i}'>{i}</td><td data-v='{sub}'><b>{sub}</b><br>"
                 f"<span style='font-size:11px;color:#66688f'>{r.category}</span></td>"
                 f"<td data-v='{r.n}'>{int(r.n)}</td>{cells}{tcell}"
                 f"{_turns_cell(x.loc[x.sub_category_norm == sub, 'turn_count'], overall_turns)}</tr>")
    head = "".join(f"<th class='sort'><span style='display:inline-flex;align-items:center;gap:6px;color:rgb({rgb})'>"
                   f"{icon(ic)}{lab}</span><br><span style='font-weight:400'>count · rate</span></th>"
                   for _, lab, rgb, ic in cols)
    html = ('<table class="t heat sortable"><thead><tr><th class="sort">#</th><th class="sort">sub-category</th>'
            f'<th class="sort">n</th>{head}<th class="sort"><span style="display:inline-flex;align-items:center;gap:6px">'
            f'{icon("calendar")}failures over time</span><br><span style="font-weight:400">weekly · peak-week share</span>'
            f'</th><th class="sort"><span style="display:inline-flex;align-items:center;gap:6px">'
            f'{icon("repeat")}turns per conversation</span><br><span style="font-weight:400">'
            f'{TURN_MIN}–{TURN_MAX} · line = avg · dashed = overall {overall_turns:.1f}</span></th>'
            f'</tr></thead><tbody>{rows}</tbody></table>')
    return html, g, x


def _sankey_sub(x: pd.DataFrame, sub: str) -> go.Figure:
    """sub_category_norm → ticket_type → user_intent → outcome."""
    g = x[x.sub_category_norm.eq(sub)].copy()
    g["outcome"] = _outcome4(g)
    short = lambda t: t if len(t) <= 42 else t[:41] + "…"
    g["intent"] = g.user_intent.map(short)
    levels = [("sub_category_norm", "sub"), ("ticket_type", "type"), ("intent", "intent"), ("outcome", "out")]
    nodes, idx = [], {}
    for col, tag in levels:
        for v in g[col].value_counts().index:
            idx[(tag, v)] = len(nodes)
            nodes.append((tag, v))
    src, tgt, val, colr = [], [], [], []
    for (a, ta), (b, tb) in zip(levels[:-1], levels[1:]):
        f = g.groupby([a, b]).size()
        for (va, vb), n in f.items():
            src.append(idx[(ta, va)]); tgt.append(idx[(tb, vb)]); val.append(int(n))
            colr.append(f"rgba({OUTCOME4[vb]},0.45)" if tb == "out" else "rgba(101,96,253,0.18)")
    ncol = [f"rgb({OUTCOME4[v]})" if t == "out" else NAVY for t, v in nodes]
    counts = {}
    for col, tag in levels:
        for v, c in g[col].value_counts().items():
            counts[(tag, v)] = int(c)
    labels = [f"{v} ({counts[(t, v)]})" for t, v in nodes]
    fig = go.Figure(go.Sankey(
        arrangement="snap",
        node=dict(label=labels, color=ncol, pad=12, thickness=12, line=dict(width=0)),
        link=dict(source=src, target=tgt, value=val, color=colr,
                  hovertemplate="%{source.label} → %{target.label}: %{value}<extra></extra>")))
    heads = ["sub-category", "ticket type", "user intent", "outcome"]
    k = len(heads) - 1
    ann = [dict(x=i / k, y=1.0, xref="paper", yref="paper", yanchor="bottom", showarrow=False,
                xanchor="left" if i == 0 else "right" if i == k else "center",
                text=f"<b>{h.upper()}</b>", font=dict(size=10, color="#66688f"))
           for i, h in enumerate(heads)]
    fig.update_layout(font=dict(size=11), margin=dict(l=10, r=10, t=34, b=10), annotations=ann)
    return fig


def sankeys_section(x: pd.DataFrame, g: pd.DataFrame, k: int = 5) -> Section:
    s = Section("ins-sankey", f"Top {k} sub-categories: where the failures come from", icon="git-branch", lede=(
        "For the top sub-categories by <b>any (OR)</b> count: sub-category → ticket type → intent → outcome. "
        f"<b style='color:rgb({TK_RGB})'>takeover only</b> · <b style='color:rgb({RO_RGB})'>reopen only</b> · "
        "<b>both</b> · <span style='color:#9a9bb5'>neither</span>. Read right to left: which intent feeds the failures."))
    for sub in g.index[:k]:
        r = g.loc[sub]
        h = max(320, 60 + 34 * x[x.sub_category_norm.eq(sub)].user_intent.nunique())
        s.add(grid(card(f"{sub} · {int(r['any'])} of {int(r.n)} with a failure ({r['any'] / r.n:.0%})",
                        fig_html(_sankey_sub(x, sub), h), ic="git-branch")))
    return s


def anatomy_section(d) -> list:
    x = _base(d)
    share = (x.bad & x.human_takeover).sum() / x.bad.sum()
    s = Section("ins-anatomy", "What 'bad outcome' really measures", icon="scale", lede=(
        f"Bad outcome is essentially takeover: {share:.0%} of bad conversations had a takeover. Reopen and thumbs down "
        "are nearly independent of takeover, so they capture a <b>different failure</b>. Slack incident excluded."))
    s.add(grid(card("What each field measures & chosen to focus", _fields_table(x),
                    "<b>Decision:</b> track <b>takeover</b> (the agent can't do it, so the fix is an integration or "
                    "automation, or accepting the handoff as by design) and <b>reopen</b> (the agent thinks it's done when "
                    "it isn't, so the fix is to correct the knowledge or the flow) as separate columns, and rank by "
                    "<b>any (OR)</b> count, i.e. how many conversations had at least one failure. Thumbs down is dropped as "
                    "too sparse; negative sentiment is dropped as unrelated to outcomes.", ic="list-ordered")))
    html, g, xx = focus_table(x)
    s.add(grid(card("Sub-categories by takeover and reopen", html,
                    "Ranked by <b>any (OR) count</b>: how many conversations had a takeover, a reopen, or both. That "
                    "measures how recurring the problem is. Click a column header to re-sort. Heat = count: violet = takeover, amber = reopen, navy = any. "
                    f"Top 5: <b>{', '.join(g.index[:5])}</b>. Complaints and the Slack incident are excluded. "
                    "<b>Failures over time</b>: weekly failures across the 13 weeks (darkest bar = peak week) and the "
                    f"peak week's share of all failures; over {CONC:.0%} gets a <b>concentrated</b> badge (a one-off "
                    "event, not a recurring issue). <b>Turns per conversation</b>: distribution of message count "
                    "(all conversations of the sub-category, shared 2–9 scale); solid line = its average, dashed = overall. "
                    + (f"Concentrated: <b>{', '.join(g.index[g.peak_week > CONC])}</b>."
                       if (g.peak_week > CONC).any() else
                       "No sub-category is concentrated: every one recurs across the timeline."),
                    ic="flame")))
    return [s, sankeys_section(xx, g)]


def build():
    d = _frame()
    s = Section("ins-freq", "How common vs how badly it ends", icon="crosshair", lede=(
        "One point per sub-category (normalised taxonomy). <b>x</b> = how many conversations; <b>y</b> = share that end "
        "badly by <b>system facts only</b>: a human took over, the employee came back within 7 days, or left a thumbs "
        "down. Bars = 95% CI. The Slack incident is split out (◆) so a one-off outage does not inflate "
        "<i>messaging</i>. Complaints (hollow) are venting, not a request the agent could resolve. Use the dropdown "
        "to switch the y metric."))
    s.add(grid(card("Frequency vs failure by sub-category", fig_html(figure(d), 620),
                    "<b>Top-right is the focus.</b> <i>vpn</i> (n=118, 70%) and <i>printing</i> (n=53, 64%) are frequent "
                    "and failing. <i>mailbox_access</i> and <i>distribution_list</i> fail around 90%, but mostly through "
                    "takeover because they need approval or an IT action, so the takeover is often the process rather "
                    "than a knowledge gap (see Don't act). <i>password_reset</i> is the most frequent and handled well (26%). These are "
                    "candidates for the drill-down, not conclusions.", ic="crosshair")))
    return [s, *anatomy_section(d)]


def timeline_strip(focus: pd.DataFrame, label: str) -> str:
    """Thin time scatter: every conversation (grey row) vs the focused issue's events (coloured by outcome)."""
    from common import card, fig_html, load_norm
    allc = load_norm()
    rng = np.random.default_rng(7)
    f = focus.assign(outcome=_outcome4(focus))
    fig = go.Figure(go.Scatter(
        x=allc.created_at, y=1 + rng.uniform(-0.28, 0.28, len(allc)), mode="markers", name="all conversations",
        marker=dict(size=4, color="rgba(102,104,143,0.25)"), hoverinfo="skip"))
    for o in ["neither", "reopen only", "takeover only", "both"]:
        x = f[f.outcome == o]
        fig.add_trace(go.Scatter(
            x=x.created_at, y=rng.uniform(-0.28, 0.28, len(x)), mode="markers", name=o,
            marker=dict(size=8, color=f"rgb({OUTCOME4[o]})", line=dict(width=0.5, color="white")),
            hovertemplate="%{x|%b %d}<extra>" + o + "</extra>"))
    fig.update_layout(legend_title_text="", margin=dict(t=30, b=30))
    fig.update_xaxes(range=[allc.created_at.min().normalize(), allc.created_at.max().normalize() + pd.Timedelta(days=1)],
                     tickformat="%b %d", dtick=7 * 86400000, showgrid=True)
    fig.update_yaxes(tickvals=[0, 1], ticktext=[f"<b>{label}</b> ({len(f)})", f"all ({len(allc)})"], range=[-0.6, 1.5],
                     showgrid=False, zeroline=False)
    first, last = f.created_at.min(), f.created_at.max()
    return card("When it happens", fig_html(fig, 200),
                f"{len(f)} events from {first:%b %d} to {last:%b %d}, against all {len(allc)} conversations in the "
                f"window ({allc.created_at.min():%b %d} – {allc.created_at.max():%b %d}). Each dot is one conversation, "
                "coloured by outcome.", ic="calendar")


def who_line(focus: pd.DataFrame, who: str) -> str:
    """'Who is affected' line: the population in words + office split vs the overall split (chi-square)."""
    from scipy.stats import chisquare
    from common import load_norm
    allc = load_norm()
    base = allc.employee_site.value_counts(normalize=True)
    obs = focus.employee_site.value_counts().reindex(base.index, fill_value=0)
    p = chisquare(obs, base * obs.sum()).pvalue
    split = " · ".join(f"{s} {obs[s] / obs.sum():.0%}" for s in base.index)
    verdict = "no office stands out" if p > 0.05 else "office mix differs from overall"
    return (f"<p class='who'><span class='em'>👥</span><span><b>Who is affected:</b> {who} "
            f"<span class='sub2'>Offices: {split} (overall "
            + " · ".join(f"{b:.0%}" for b in base) + f"; χ² p {'&lt; 0.01' if p < 0.01 else f'= {p:.2f}'}, {verdict}).</span></span></p>")
