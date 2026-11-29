"""EDA tab: one card per column. Title, short stats, best-fit plot, coloured by enrichment version."""
from html import escape

import pandas as pd
import plotly.graph_objects as go

from common import Section, card, fig_html, grid, load
from icons import COLUMN
from theme import PRIMARY, VERSION

V = "enrichment_version"
EMPTY = "(empty)"
TOP = 15

# column -> (title, kind). kinds: id, const, cat, bool, num, time, text, list, email, ticket, transcript
COLS = {
    "Identifiers & timing": {
        "conversation_id": ("Conversation ID", "id"),
        "tenant_id": ("Tenant", "const"),
        "created_at": ("Conversation start (weekly)", "time"),
        "evaluated_at": ("Enrichment run time (weekly)", "time"),
        "enrichment_version": ("Enrichment pipeline version", "cat"),
        "model_id": ("Enrichment model", "cat"),
        "input_tokens": ("Enrichment input tokens", "num"),
        "output_tokens": ("Enrichment output tokens", "num"),
        "channel": ("Channel", "cat"),
    },
    "What was asked": {
        "category": ("Category", "cat"),
        "sub_category": ("Sub-category", "cat"),
        "ticket_type": ("Ticket type", "cat"),
        "user_request": ("User request (summary)", "text"),
        "user_intent": ("User intent", "text"),
        "entities": ("Entities mentioned", "list"),
        "symptom": ("Symptom", "text"),
        "edge_cases": ("Edge cases", "text"),
        "required_information": ("Required information", "text"),
        "desk_id": ("Desk ID", "const"),
        "desk_name": ("Desk", "const"),
        "subdesk_id": ("Sub-desk ID", "cat"),
        "subdesk_name": ("Sub-desk", "cat"),
        "desk_confidence": ("Routing confidence", "num"),
        "desk_classification_method": ("Routing method", "cat"),
    },
    "How it went": {
        "resolution": ("Resolution (LLM)", "cat"),
        "resolution_reasoning": ("Resolution reasoning", "text"),
        "resolution_insights": ("Resolution insights", "text"),
        "solution_steps": ("Solution steps", "text"),
        "sentiment": ("Sentiment (LLM)", "cat"),
        "sentiment_reasoning": ("Sentiment reasoning", "text"),
        "interest_level": ("Interest level (LLM)", "cat"),
        "interest_level_reasoning": ("Interest-level reasoning", "text"),
        "turn_count": ("Turn count", "num"),
    },
    "Ticket facts": {
        "ticket_created": ("Ticket created", "bool"),
        "ticket_id": ("Ticket ID", "ticket"),
        "human_takeover": ("Human takeover", "bool"),
        "reopened_within_7d": ("Reopened within 7 days", "bool"),
    },
    "Feedback": {
        "feedback_rating": ("Feedback rating", "cat"),
        "feedback_text": ("Feedback text", "text"),
    },
    "Employee": {
        "employee_email": ("Employee (conversations per person)", "email"),
        "employee_site": ("Office", "cat"),
        "employee_department": ("Department", "cat"),
        "employee_tenure_months": ("Tenure (months)", "num"),
    },
    "Transcript": {
        "conversation_content": ("Transcript messages by author", "transcript"),
    },
}

GROUP_ICON = {
    "Identifiers & timing": "clock", "What was asked": "inbox", "How it went": "activity",
    "Ticket facts": "ticket", "Feedback": "thumbs-up", "Employee": "users", "Transcript": "messages-square",
}

ORDER = {
    "sentiment": ["negative", "neutral", "positive"],
    "interest_level": ["low", "medium", "high"],
    "resolution": ["resolved_by_harmony", "escalated", "unresolved", "unknown"],
    "feedback_rating": ["thumbs_up", "thumbs_down", EMPTY],
}


# ---------- helpers ----------------------------------------------------------
def _blank(s: pd.Series) -> pd.Series:
    return s.isna() | s.astype(str).str.strip().isin(["", "[]", "None", "nan"])


def _stats(items) -> str:
    return '<p class="stats">' + "".join(f"<span><b>{v}</b> {k}</span>" for k, v in items) + "</p>"


def _pct(x: float) -> str:
    return f"{x:.0%}" if x >= 0.01 or x == 0 else "<1%"


def _short(s: str, n: int = 55) -> str:
    return s if len(s) <= n else s[: n - 1] + "…"


ALL = "all"  # pseudo-version used when render_groups(split=False)
SPLIT = "_split"  # internal colour/series column set by render_groups


def _vname(v) -> str:
    return "all conversations" if v == ALL else f"v{v}"


def _vcol(v) -> str:
    return VERSION.get(v, PRIMARY)


def _vers(d) -> list:
    return sorted(d[SPLIT].unique())


def _bars(counts: pd.DataFrame, horizontal: bool, order=None) -> go.Figure:
    """counts: index=value, columns=versions. Stacked bars, hover shows % within version."""
    if order:
        counts = counts.reindex([o for o in order if o in counts.index] + [i for i in counts.index if i not in order])
    elif horizontal:
        counts = counts.loc[counts.sum(axis=1).sort_values().index]
    share = counts / counts.sum()
    labels = [_short(str(i), 34 if _COMPACT else 55) for i in counts.index]
    fig = go.Figure()
    for v in counts.columns:
        common = dict(name=_vname(v), marker_color=_vcol(v), customdata=list(zip(share[v], counts.index)),
                      hovertemplate="%{customdata[1]}<br>%{value} conv · %{customdata[0]:.0%} of " + _vname(v)
                                    + "<extra></extra>")
        if horizontal:
            fig.add_bar(y=labels, x=counts[v], orientation="h", **common)
        else:
            fig.add_bar(x=labels, y=counts[v], **common)
    fig.update_layout(barmode="stack", legend_title_text="", showlegend=len(counts.columns) > 1)
    if _COMPACT:
        fig.update_layout(font_size=11, margin=dict(t=10, b=24))
        fig.update_yaxes(tickfont_size=10, dtick=1 if horizontal else None)
    return fig


_COMPACT = False  # set by render_groups(compact=True): smaller plots, denser grid


def _height(n_bars: int) -> int:
    return max(170, 50 + 19 * n_bars) if _COMPACT else max(300, 90 + 24 * n_bars)


def _fh(h: int) -> int:
    """Fixed plot height, shrunk in compact mode."""
    return int(h * 0.55) if _COMPACT else h


def _crosstab(values: pd.Series, d: pd.DataFrame) -> pd.DataFrame:
    return pd.crosstab(values, d[SPLIT]).reindex(columns=_vers(d), fill_value=0)


# ---------- per-kind renderers: return (stats_html, plot_html) ---------------
def r_cat(d, c):
    s = d[c].where(~_blank(d[c]), EMPTY).astype(str)
    vc = s.value_counts()
    st = _stats([("unique", vc.size), ("empty", _pct((s == EMPTY).mean())),
                 ("top", f"{escape(_short(vc.index[0], 40))} ({_pct(vc.iloc[0] / len(s))})")])
    xt = _crosstab(s, d)
    horiz = len(xt) > 6 or xt.index.str.len().max() > 14
    return st, fig_html(_bars(xt, horiz, ORDER.get(c)), _height(len(xt)) if horiz else _fh(320))


def r_bool(d, c):
    s = d[c].map({True: "true", False: "false"})
    by = d.groupby(SPLIT)[c].mean()
    st = _stats([("true", _pct(d[c].mean()))] + ([(f"true in v{v}", _pct(by[v])) for v in by.index] if len(by) > 1 else []))
    if _COMPACT:
        return st, fig_html(_bars(_crosstab(s, d), True, ["false", "true"]), 130)
    return st, fig_html(_bars(_crosstab(s, d), False, ["true", "false"]), 300)


def r_num(d, c):
    s = d[c]
    med = d.groupby(SPLIT)[c].median()
    st = _stats([("median", f"{s.median():g}"), ("mean", f"{s.mean():.1f}"), ("range", f"{s.min():g}–{s.max():g}")]
                + ([(f"median v{v}", f"{med[v]:g}") for v in med.index] if len(med) > 1 else []))
    fig = go.Figure()
    discrete = s.nunique() <= 15
    for v, g in d.groupby(SPLIT):
        if discrete:
            vc = g[c].value_counts().sort_index()
            fig.add_bar(x=vc.index, y=vc.values, name=_vname(v), marker_color=_vcol(v))
        else:
            fig.add_histogram(x=g[c], name=_vname(v), marker_color=_vcol(v), opacity=0.75, nbinsx=40)
    fig.update_layout(barmode="stack" if discrete else "overlay", bargap=0.08, showlegend=d[SPLIT].nunique() > 1)
    return st, fig_html(fig, _fh(320))


def r_time(d, c):
    s = d[c]
    wk = s.dt.to_period("W").dt.start_time
    st = _stats([("from", f"{s.min():%Y-%m-%d}"), ("to", f"{s.max():%Y-%m-%d}"),
                 ("per week (median)", int(wk.value_counts().median()))])
    xt = pd.crosstab(wk, d[SPLIT]).reindex(columns=_vers(d), fill_value=0)
    fig = go.Figure([go.Bar(x=xt.index, y=xt[v], name=_vname(v), marker_color=_vcol(v)) for v in xt.columns])
    fig.update_layout(barmode="stack", showlegend=len(xt.columns) > 1)
    return st, fig_html(fig, _fh(320))


def r_text(d, c):
    blank = _blank(d[c])
    s = d[c].where(~blank, EMPTY).astype(str)
    vc = s.value_counts()
    filled = s[~blank]
    st = _stats([("filled", _pct(1 - blank.mean())), ("unique", filled.nunique()),
                 ("median length", f"{filled.str.len().median():.0f} chars" if len(filled) else "–")])
    top = vc.index[:TOP]
    xt = _crosstab(s.where(s.isin(top)), d)
    note = f"<p class='note'>Top {TOP} of {vc.size} values.</p>" if vc.size > TOP else ""
    return st + note, fig_html(_bars(xt, True), _height(len(xt)))


def r_list(d, c):
    n = d[c].apply(lambda x: len(x) if isinstance(x, list) else 0)
    ex = d[[c, SPLIT]].explode(c).dropna(subset=[c])
    vc = ex[c].value_counts()
    st = _stats([("unique entities", vc.size), ("rows with none", _pct((n == 0).mean())),
                 ("per row (mean)", f"{n.mean():.1f}")])
    top = vc.index[:TOP]
    ex = ex[ex[c].isin(top)]
    xt = pd.crosstab(ex[c], ex[SPLIT]).reindex(columns=_vers(d), fill_value=0)
    return st + f"<p class='note'>Top {TOP} of {vc.size} entities.</p>", fig_html(_bars(xt, True), _height(len(xt)))


def r_email(d, c):
    per = d.groupby(c).size()
    st = _stats([("employees", per.size), ("with >1 conversation", int((per > 1).sum())), ("max per person", per.max())])
    cnt = d[c].map(per).astype(str).rename("conversations per employee")
    return st, fig_html(_bars(_crosstab(cnt, d), False), _fh(300))


def r_ticket(d, c):
    blank = _blank(d[c])
    ids = d.loc[~blank, c]
    pre = d[c].where(~blank, EMPTY).astype(str).str.split("-").str[0]
    st = _stats([("filled", _pct(1 - blank.mean())), ("unique IDs", ids.nunique()),
                 ("IDs on >1 conversation", int((ids.value_counts() > 1).sum()))])
    return st, fig_html(_bars(_crosstab(pre.rename("prefix"), d), False), _fh(300))


def r_transcript(d, c):
    rows = d[[c, SPLIT]].explode(c)
    rows["actor_role"] = rows[c].str.get("actor_role")
    has_op = d[c].apply(lambda t: any(m.get("actor_role") == "it_operator" for m in t))
    st = _stats([("messages", f"{len(rows):,}"), ("per conversation (median)", int(d[c].str.len().median())),
                 ("with IT operator", _pct(has_op.mean()))])
    xt = pd.crosstab(rows["actor_role"], rows[SPLIT]).reindex(columns=_vers(d), fill_value=0)
    return st, fig_html(_bars(xt, False, ["employee", "agent", "it_operator"]), _fh(300))


def r_id(d, c):
    return _stats([("unique", f"{d[c].nunique():,}"), ("rows", f"{len(d):,}")]), ""


def r_const(d, c):
    return _stats([("unique", d[c].nunique()), ("value", escape(str(d[c].iloc[0])))]), ""


R = {"cat": r_cat, "bool": r_bool, "num": r_num, "time": r_time, "text": r_text, "list": r_list,
     "email": r_email, "ticket": r_ticket, "transcript": r_transcript, "id": r_id, "const": r_const}


def render_groups(d, cols: dict, prefix: str, lede: str, group_icon: dict, split: bool = True,
                  compact: bool = False) -> list:
    """One Section per group; one card per column. cols = {group: {column: (title, kind)}}.
    split=False draws every conversation as one series (no v1/v2 colouring)."""
    global _COMPACT
    _COMPACT = compact
    d = d.assign(**{SPLIT: d[V] if split else ALL})
    n = d[SPLIT].value_counts().sort_index()
    legend = " · ".join(f'<span style="color:{_vcol(v)}">■</span> {_vname(v)} ({n[v]} conv)' for v in n.index)
    out = []
    for i, (group, gcols) in enumerate(cols.items()):
        s = Section(f"{prefix}-{i}", group, (lede.format(n=len(d), legend=legend) if i == 0 else ""),
                    icon=group_icon.get(group, "sparkles"))
        cards = []
        for c, (title, kind) in gcols.items():
            st, plot = R[kind](d, c)
            cards.append(card(f'{title} <code class="col">{c}</code>', st + plot, ic=COLUMN.get(c, "sparkles")))
        g = grid(*cards)
        s.add(g.replace('class="grid"', 'class="grid compact"', 1) if compact else g)
        out.append(s)
    _COMPACT = False
    return out


def build():
    return render_groups(load(), COLS, "dist",
                         "Raw distribution of every column, {n:,} deduplicated conversations. "
                         "Colour = enrichment version: {legend}. Hover a bar for the share within its version.",
                         GROUP_ICON)
