"""Insights › Frequency vs failure: how common each issue is vs how often it ends badly.

Bad outcome (system facts only, no LLM labels) = human_takeover OR reopened_within_7d OR thumbs_down.
One point per sub_category_norm; the Slack incident is split out as its own point.
"""
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from common import Section, card, flag, grid, fig_html, load_norm, table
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



# ======================================================================== metric anatomy + focus options
def _anatomy(d: pd.DataFrame):
    """Incident excluded. Returns (component table, options table, key numbers)."""
    x = d[~d.is_incident].copy()
    x["agent_fail"] = x.resolution.isin(["unresolved", "unknown"])
    comp = {"human_takeover": "The agent handed off. Partly by design: {design:.0%} of takeovers have an approval "
                              "step or an IT resolver.",
            "reopened_within_7d": "The agent 'resolved' it but the fix didn't stick: a hidden failure.",
            "thumbs_down": "Too sparse ({rated} ratings). Use only as support.",
            "neg": "Not related to bad outcomes, so it doesn't measure performance."}
    names = {"human_takeover": "human_takeover", "reopened_within_7d": "reopened_within_7d",
             "thumbs_down": "thumbs down", "neg": "negative sentiment (LLM)"}
    g = x.groupby("sub_category_norm").agg(
        n=("bad", "size"), bad=("bad", "mean"), human_takeover=("human_takeover", "mean"),
        reopened_within_7d=("reopened_within_7d", "mean"), neg=("neg", "mean"),
        td=("thumbs_down", "sum"), rated=("rated", "sum"))
    g["thumbs_down"] = g.td / g.rated.replace(0, np.nan)
    design = (x.human_takeover & (x.act_approval | x.resolver.eq("IT"))).sum() / x.human_takeover.sum()
    rows = []
    for c, txt in comp.items():
        r_row = x[[c, "bad"]].astype(int).corr().iloc[0, 1]
        r_sub = g[[c, "bad"]].corr().iloc[0, 1]
        rows.append({"field": names[c], "corr. with bad (per conversation)": f"{r_row:.2f}",
                     "corr. with bad (per sub-category)": f"{r_sub:.2f}",
                     "what it means": txt.format(design=design, rated=int(x.rated.sum()))})
    t1 = pd.DataFrame(rows)

    base = x.bad.mean()
    gg = g.drop(index=["complaint"], errors="ignore").copy()
    gg["excess"] = gg.n * (gg.bad - base)
    x["avoidable"] = x.reopened_within_7d | x.thumbs_down | (x.human_takeover & ~x.act_approval)
    gg["avoid_n"] = x.groupby("sub_category_norm").avoidable.sum()
    gg["takeover_n"] = (gg.n * gg.human_takeover).round().astype(int)
    gg["reopen_n"] = (gg.n * gg.reopened_within_7d).round().astype(int)
    top = lambda col, fmt: ", ".join(f"{i} ({fmt(v)})" for i, v in gg[col].sort_values(ascending=False).head(3).items())
    t2 = pd.DataFrame([
        dict(option="A. Excess failures", ranking=f"n × (bad rate − {base:.0%} baseline)",
             top_3=top("excess", lambda v: f"+{v:.0f}"), trade_off="Simple, but it's really only a takeover ranking."),
        dict(option="B. Rate only", ranking="bad rate", top_3=top("bad", lambda v: f"{v:.0%}"),
             trade_off="Ignores volume and favours small groups."),
        dict(option="C. Avoidable failures", ranking="reopen, thumbs down, or a takeover with no approval step",
             top_3=top("avoid_n", lambda v: f"{v:.0f}"),
             trade_off="Strips out by-design handoffs. Crude for now: the by-design rule only checks the approval tag. "
                       "Needs a transcript check."),
        dict(option="D. Two lenses (recommended)",
             ranking="two separate rankings: takeover count, and separately reopen count (not combined with OR, "
                     "because takeover would dominate and it becomes option A)",
             top_3=f"{top('takeover_n', lambda v: f'{v} takeovers').split(', ')[0]}; "
                   f"{top('reopen_n', lambda v: f'{v} reopens').split(', ')[0]}; then printing or mailbox_access",
             trade_off="Captures both failure modes, and each maps to a different fix (integration or automation vs. "
                       "correcting knowledge or flow)."),
    ])
    share = (x.bad & x.human_takeover).sum() / x.bad.sum()
    return t1, t2, dict(share=share, base=base)


def anatomy_section(d) -> Section:
    t1, t2, k = _anatomy(d)
    s = Section("ins-anatomy", "What 'bad outcome' really measures, and how to pick the top 3", icon="scale", lede=(
        f"Bad outcome is essentially takeover: {k['share']:.0%} of bad conversations had a takeover. Reopen and "
        "thumbs down are nearly independent of takeover, so they capture a <b>different failure</b>. "
        "Slack incident excluded."))
    t1b = t1.copy()
    for col in [c for c in t1b if c.startswith("corr.")]:
        i = t1b[col].astype(float).idxmax()
        t1b.loc[i, col] = f"§{t1b.loc[i, col]}§"
    t1_html = table(t1b)
    while "§" in t1_html:
        t1_html = t1_html.replace("§", "<b>", 1).replace("§", "</b>", 1)
    s.add(grid(card("What each field measures", t1_html,
                    "Two failure modes: <b>the agent can't do it</b> (takeover) and <b>the agent thinks it's done when "
                    "it isn't</b> (reopen). A single composite hides the second.", ic="list-ordered")))
    s.add(grid(card("Ways to pick the top 3", table(t2),
                    "<b>Recommended: D.</b> The third pick, printing vs mailbox_access, depends on a transcript check "
                    "of whether their takeovers are avoidable.", ic="target")))
    return s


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
                    "takeover because they need approval or an IT action, so they look like integration candidates rather "
                    "than knowledge gaps. <i>password_reset</i> is the most frequent and handled well (26%). These are "
                    "candidates for the drill-down, not conclusions.", ic="crosshair")))
    return [s, anatomy_section(d)]
