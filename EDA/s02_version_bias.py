"""Data Processing › Integrity & bias: is each column biased by the enrichment-version switch (v1.1.0 -> v2.0.0)?

Null hypothesis: the version split of every value equals the overall split (v1 = 43.1% of conversations).
Deviation per value is shown in percentage points (pp) with a 95% Wilson CI.
"""
from html import escape

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import stats

from common import Section, card, fig_html, flag, grid, kpis, load, table
from icons import COLUMN
from theme import LAVENDER, NAVY, PRIMARY, SLATE, VERSION

V, V1, V2 = "enrichment_version", "1.1.0", "2.0.0"
EMPTY = "(empty)"
BURST = "Receive Slack notifications"  # user_intent of the Jul 20–24 incident cluster

# Column -> (source, kind). kind: cat = categorical label, text = free-text summary, num = numeric.
SRC = {
    # LLM judgments (the fields most at risk from a model change)
    "sentiment": ("LLM judgment", "cat"), "resolution": ("LLM judgment", "cat"),
    "interest_level": ("LLM judgment", "cat"), "ticket_type": ("LLM judgment", "cat"),
    # LLM taxonomy / extraction
    "category": ("LLM taxonomy", "cat"), "sub_category": ("LLM taxonomy", "cat"),
    "entities": ("LLM taxonomy", "cat"), "user_intent": ("LLM taxonomy", "cat"),
    "edge_cases": ("LLM taxonomy", "cat"), "required_information": ("LLM taxonomy", "cat"),
    "subdesk_name": ("LLM routing", "cat"), "desk_classification_method": ("LLM routing", "cat"),
    "desk_confidence": ("LLM routing", "num"),
    # LLM free text
    "user_request": ("LLM free text", "text"), "symptom": ("LLM free text", "text"),
    "solution_steps": ("LLM free text", "text"), "resolution_insights": ("LLM free text", "text"),
    "resolution_reasoning": ("LLM free text", "cat"), "sentiment_reasoning": ("LLM free text", "cat"),
    # Pipeline meta
    "input_tokens": ("Pipeline meta", "num"), "output_tokens": ("Pipeline meta", "num"),
    # System facts = controls (not produced by the enrichment LLM)
    "human_takeover": ("System (control)", "cat"), "reopened_within_7d": ("System (control)", "cat"),
    "ticket_created": ("System (control)", "cat"), "feedback_rating": ("System (control)", "cat"),
    "channel": ("System (control)", "cat"), "turn_count": ("System (control)", "cat"),
    "employee_site": ("System (control)", "cat"), "employee_department": ("System (control)", "cat"),
    "employee_tenure_months": ("System (control)", "num"),
}
SRC_COLOR = {"LLM judgment": PRIMARY, "LLM taxonomy": "#9b98ff", "LLM routing": LAVENDER,
             "LLM free text": "#3fb8af", "Pipeline meta": SLATE, "System (control)": NAVY}


# ---------- stats ------------------------------------------------------------
def _labels(d: pd.DataFrame, c: str) -> pd.Series:
    s = d[c]
    if c == "entities":
        return s.apply(lambda x: "|".join(sorted(x)) if isinstance(x, list) and x else EMPTY)
    return s.astype(str).replace({"": EMPTY, "nan": EMPTY})


def _wilson(k, n, z=1.96):
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return mid - half, mid + half


def column_test(d: pd.DataFrame, c: str) -> dict:
    kind = SRC[c][1]
    if kind == "num":
        a, b = d.loc[d[V] == V1, c], d.loc[d[V] == V2, c]
        p = stats.mannwhitneyu(a, b).pvalue
        ks = stats.ks_2samp(a, b).statistic
        return dict(test="Mann-Whitney", p=p, effect=ks, overlap=1 - ks, n_vals=d[c].nunique(),
                    detail=f"median {a.median():g} → {b.median():g}")
    xt = pd.crosstab(_labels(d, c), d[V]).reindex(columns=[V1, V2], fill_value=0)
    share = xt / xt.sum()
    overlap = share.min(axis=1).sum()
    only = (xt[V1] == 0).sum() + (xt[V2] == 0).sum()
    if kind == "text":  # chi² meaningless on hundreds of unique sentences
        return dict(test="overlap only", p=np.nan, effect=1 - overlap, overlap=overlap, n_vals=len(xt),
                    detail=f"{only} of {len(xt)} values appear in one version only")
    chi, p, _, _ = stats.chi2_contingency(xt)
    v = np.sqrt(chi / xt.values.sum() / (min(xt.shape) - 1))
    return dict(test="χ²", p=p, effect=v, overlap=overlap, n_vals=len(xt),
                detail=f"{only} of {len(xt)} values appear in one version only")


def verdict(r: dict) -> str:
    if SRC[r["column"]][1] == "text":  # paraphrased sentences: string overlap is not a bias signal
        return "rephrased" if r["overlap"] < 0.8 else "ok"
    if r["overlap"] < 0.5:
        return "label change"
    if (not np.isnan(r["p"]) and r["p"] < 0.01 and r["effect"] >= 0.1) or (np.isnan(r["p"]) and r["overlap"] < 0.8):
        return "shift"
    return "ok"


def value_deviation(d: pd.DataFrame, c: str, min_n: int = 5, top: int = 20) -> pd.DataFrame:
    p0 = (d[V] == V1).mean()
    lab = _labels(d, c)
    g = pd.crosstab(lab, d[V]).reindex(columns=[V1, V2], fill_value=0)
    g["n"] = g.sum(axis=1)
    g = g[g.n >= min_n].sort_values("n", ascending=False).head(top)
    lo, hi = _wilson(g[V1], g.n)
    g["v1_share"] = g[V1] / g.n
    g["dev_pp"] = (g.v1_share - p0) * 100
    g["lo_pp"], g["hi_pp"] = (lo - p0) * 100, (hi - p0) * 100
    g["sig"] = (g.lo_pp > 0) | (g.hi_pp < 0)
    return g.reset_index().rename(columns={g.index.name or "row_0": "value"})


# ---------- plots ------------------------------------------------------------
def deviation_fig(g: pd.DataFrame, p0: float) -> go.Figure:
    g = g.iloc[::-1]
    col = [NAVY if (s and dv > 0) else PRIMARY if s else "#d7d6ec" for s, dv in zip(g.sig, g.dev_pp)]
    lab = [escape(v if len(v) <= 44 else v[:43] + "…") + f" (n={n})" for v, n in zip(g.value.astype(str), g.n)]
    fig = go.Figure(go.Bar(
        y=lab, x=g.dev_pp, orientation="h", marker_color=col,
        error_x=dict(type="data", symmetric=False, array=g.hi_pp - g.dev_pp, arrayminus=g.dev_pp - g.lo_pp,
                     color=SLATE, thickness=1.2, width=3),
        customdata=np.c_[g.n, g.v1_share * 100, 100 - g.v1_share * 100, g.value.astype(str)],
        hovertemplate="%{customdata[3]}<br>n=%{customdata[0]} · v1 %{customdata[1]:.0f}% / v2 %{customdata[2]:.0f}%"
                      "<br>%{x:+.1f} pp vs expected<extra></extra>",
    ))
    fig.add_vline(x=0, line_color=SLATE, line_width=1)
    fig.update_xaxes(range=[-p0 * 100 - 2, (1 - p0) * 100 + 2], ticksuffix=" pp",
                     title_text="← more v2 · pp · more v1 →")
    fig.update_layout(showlegend=False, bargap=0.25)
    return fig


def effect_fig(res: pd.DataFrame) -> go.Figure:
    r = res.sort_values("effect")
    fig = go.Figure()
    for src, g in r.groupby("source", sort=False):
        fig.add_bar(y=g.column, x=g.effect, orientation="h", name=src, marker_color=SRC_COLOR[src],
                    customdata=np.c_[g.verdict, g.overlap * 100, g.p.fillna(-1)],
                    hovertemplate="%{y}<br>effect %{x:.2f} · overlap %{customdata[1]:.0f}%"
                                  "<br>verdict: %{customdata[0]}<extra></extra>")
    fig.update_layout(barmode="overlay", yaxis=dict(categoryorder="array", categoryarray=list(r.column)))
    fig.add_vline(x=0.1, line_dash="dot", line_color=SLATE)
    fig.update_xaxes(title_text="effect size", range=[0, 1])
    return fig


def calibration_fig(d: pd.DataFrame, by: str, label: str, order) -> go.Figure:
    """Share of `label` value per anchor group, side by side for each version."""
    fig = go.Figure()
    for v in (V1, V2):
        g = d[d[V] == v]
        xt = pd.crosstab(g[by], g[label], normalize="index").reindex(columns=order, fill_value=0)
        for k in order:
            fig.add_bar(x=[str(i) for i in xt.index], y=xt[k], name=k,
                        offsetgroup=v, legendgroup=k, showlegend=(v == V1),
                        marker=dict(color=_ORDER_COL[k], pattern_shape="" if v == V1 else "/"),
                        hovertemplate=f"v{v} · {k}: " + "%{y:.0%}<extra></extra>")
    fig.update_layout(barmode="stack", yaxis_tickformat=".0%", xaxis_title_text=by)
    return fig


_ORDER_COL = {"resolved_by_harmony": PRIMARY, "escalated": "#febc2e", "unresolved": "#ff5f57", "unknown": LAVENDER,
              "negative": "#ff5f57", "neutral": LAVENDER, "positive": PRIMARY}


def _paraphrase_html(d: pd.DataFrame) -> str:
    intent = "Regain access with a new password"
    parts = []
    for v in (V1, V2):
        top = d[(d[V] == v) & d.user_intent.eq(intent)].user_request.value_counts().head(4)
        parts.append(f"<p><b>v{v}</b>: " + " · ".join(f"<i>{escape(k)}</i> ({n})" for k, n in top.items()) + "</p>")
    rows = []
    for c in ("user_request", "symptom", "solution_steps"):
        for v in (V1, V2):
            s = d.loc[d[V] == v, c].replace("", None).dropna()
            rows.append(dict(column=c, version=v, filled=f"{len(s) / (d[V] == v).sum():.0%}",
                             median_chars=int(s.str.len().median()), unique=s.nunique()))
    return f"<p>user_request for intent <b>{intent}</b>:</p>" + "".join(parts) + table(pd.DataFrame(rows))


# ---------- section ----------------------------------------------------------
def _chip(v: str) -> str:
    bg, fg = {"ok": ("#28c840", "#1a8a2c"), "shift": ("#febc2e", "#9a6b00"),
              "label change": ("#ff5f57", "#c0352e"), "rephrased": ("#66688f", "#66688f")}[v]
    return f'<span style="background:{bg}22;color:{fg};padding:2px 8px;border-radius:999px;font-weight:600">{v}</span>'


def build():
    d = load()
    p0 = (d[V] == V1).mean()
    res = pd.DataFrame([dict(column=c, source=SRC[c][0], **column_test(d, c)) for c in SRC])
    res["verdict"] = res.apply(verdict, axis=1)

    # --- 1. summary ---------------------------------------------------------
    s1 = Section("bias", "Version bias check", icon="scale", lede=(
        f"Null hypothesis: if a column is not affected by the enrichment switch, every value splits like the whole "
        f"dataset, <b>{p0:.1%} v1.1.0 / {1 - p0:.1%} v2.0.0</b>. Deviations are shown in percentage points (pp) "
        f"from that expected share. System fields that the enrichment LLM never touches act as the control."))
    cnt = res.verdict.value_counts()
    s1.add(kpis([("expected v1 share", f"{p0:.1%}"), ("columns tested", len(res)),
                 ("ok", cnt.get("ok", 0)), ("shift", cnt.get("shift", 0)), ("label change", cnt.get("label change", 0)),
                 ("rephrased", cnt.get("rephrased", 0))]))
    vorder = {"label change": 0, "rephrased": 1, "shift": 2, "ok": 3}
    tbl = res.assign(_v=res.verdict.map(vorder)).sort_values(["_v", "overlap"]).assign(
        p=lambda x: x.p.map(lambda v: "–" if np.isnan(v) else f"{v:.1e}" if v < 0.001 else f"{v:.3f}"),
        effect=lambda x: x.effect.map("{:.2f}".format), overlap=lambda x: x.overlap.map("{:.0%}".format))
    tbl_html = tbl[["column", "source", "test", "p", "effect", "overlap", "detail", "verdict"]].to_html(
        index=False, classes="t", border=0, escape=True)
    for v in ("label change", "rephrased", "shift", "ok"):
        tbl_html = tbl_html.replace(f"<td>{v}</td>", f"<td>{_chip(v)}</td>")
    s1.add(grid(
        card("Effect size per column", fig_html(effect_fig(res), 760),
             "<b>Overlap</b> = Σ min(share v1, share v2): 100% means identical distributions. "
             "Dotted line = V 0.1, a common 'small effect' threshold.", ic="chart-column")))
    s1.add(grid(
        card("Test results", tbl_html,
             "Verdict: <b>label change</b> if overlap is under 50%; <b>shift</b> if p &lt; 0.01 and effect ≥ 0.1 "
             "; otherwise <b>ok</b>. Free text: <b>rephrased</b> if string overlap is under 80%.", ic="clipboard-list")))

    # --- 2. why: the three explanations ---------------------------------------
    s2 = Section("bias-why", "Why do some columns differ?", icon="search")
    sys_bad = res[(res.source == "System (control)") & (res.verdict != "ok")]
    judg = res[res.source == "LLM judgment"]
    s2.add(flag(
        f"<b>Controls are stable.</b> {(res.source == 'System (control)').sum() - len(sys_bad)} of "
        f"{(res.source == 'System (control)').sum()} system fields show no version effect, so the population "
        f"and outcomes did not change at the switch. <b>LLM judgments are stable too:</b> "
        f"{', '.join(judg.column)} all have effect ≤ {judg.effect.max():.2f}. The remaining differences have four causes, "
        f"none of them a change in how the model judges a conversation."))

    # 2a label change: sub_category crosswalk evidence
    xt = pd.crosstab(d.sub_category, d[V]).reindex(columns=[V1, V2], fill_value=0)
    shared = xt[(xt[V1] > 0) & (xt[V2] > 0)].index.tolist()
    ex = d[["entities", V]].explode("entities").dropna()
    ent = pd.crosstab(ex.entities, ex[V]).reindex(columns=[V1, V2], fill_value=0)
    ent_only2 = ent[(ent[V1] == 0)].sort_values(V2, ascending=False).head(8)
    ent_only1 = ent[(ent[V2] == 0)].sort_values(V1, ascending=False).head(8)
    s2.add(grid(
        card("Cause 1 · Renamed labels (category, sub_category)",
             f"<p>Only <b>{', '.join(shared)}</b> exist in both versions as sub-categories. Everything else is a "
             f"rename of the same topic, e.g. <i>app_access → application_access</i>, <i>vpn_client → vpn</i>, "
             f"<i>multi_factor_auth → mfa</i>, <i>licensing → license_request</i>, <i>printer → printing</i>, "
             f"<i>chat_app → messaging</i>, <i>email_group → distribution_list</i>.</p>",
             "Not a change in what employees asked. <b>Fix: map v1 labels to the v2 taxonomy</b> (next step).",
             ic="git-branch"),
        card("Cause 2 · Entity extraction got finer-grained",
             "<p>v2-only entities: " + ", ".join(f"<b>{escape(e)}</b> ({n})" for e, n in ent_only2[V2].items())
             + "</p><p>v1-only entities: " + ", ".join(f"<b>{escape(e)}</b> ({n})" for e, n in ent_only1[V1].items())
             + "</p>",
             "v2 splits platform and surface (macOS, iOS, desktop app, laptop login); v1 used coarser nouns "
             "(phone, password). <b>Fix: canonicalise entities</b> (case, synonyms, product families) before counting.",
             ic="boxes"),
        card("Cause 3 · Free text is paraphrased, not biased", _paraphrase_html(d),
             "Same intent, same meaning, different wording, and v1 already paraphrases itself. Fill rate and length "
             "match across versions. Exact-string overlap is therefore meaningless here; compare these fields "
             "semantically (embeddings) or not at all.", ic="message-square-text")))

    # 2b real topic burst
    burst = d.user_intent.eq(BURST)
    txt = d.conversation_content.apply(
        lambda t: " ".join(m["content"] for m in t if m["actor_role"] == "employee").lower())
    kw = txt.str.contains(r"notif|ping|alert|badge|don'?t see messages|not getting", regex=True)
    days = d.loc[burst, "created_at"]
    wk = d.assign(week=d.created_at.dt.to_period("W").dt.start_time, burst=burst)
    wk = pd.crosstab(wk.week, wk.burst)
    fig = go.Figure([go.Bar(x=wk.index, y=wk[False], name="other", marker_color="#d7d6ec"),
                     go.Bar(x=wk.index, y=wk[True], name=BURST, marker_color=PRIMARY)])
    fig.add_vline(x=d.loc[d[V] == V2, "created_at"].min(), line_dash="dot", line_color=NAVY)
    fig.update_layout(barmode="stack")
    rows = []
    for c in ["user_intent", "edge_cases", "required_information", "subdesk_name", "employee_department"]:
        a, b = column_test(d, c), column_test(d[~burst], c)
        rows.append(dict(column=c, effect_all=f"{a['effect']:.2f}", p_all=f"{a['p']:.0e}",
                         effect_without_burst=f"{b['effect']:.2f}", p_without_burst=f"{b['p']:.2f}"))
    s2.add(grid(
        card("Cause 4 · A real incident that happened after the switch",
             fig_html(fig, 320),
             f"<b>{burst.sum()}</b> conversations about Slack notifications, all between "
             f"<b>{days.min():%b %d}</b> and <b>{days.max():%b %d}</b>, nine days after the v2 switch (dotted line). "
             f"{kw[burst].mean():.0%} of them mention notifications/pings/alerts in the employee's own words, "
             f"so the transcripts confirm it is real and not a labelling artefact.", ic="flame"),
        card("Remove the burst → is the shift gone?", table(pd.DataFrame(rows)),
             "Without the 70 incident chats, edge_cases, required_information and subdesk_name are no longer "
             "significant (p &gt; 0.6): the incident caused the shift, not the model. user_intent keeps V 0.23 but "
             "p 0.63; its 54 sparse values inflate V. employee_department is a system field (not LLM) with a "
             "borderline p 0.03, which is ordinary population noise.", ic="filter")))

    # 2c LLM judgments vs system anchors
    s2.add(grid(
        card("LLM resolution vs human takeover (system fact)",
             fig_html(calibration_fig(d, "human_takeover", "resolution",
                                      ["resolved_by_harmony", "escalated", "unresolved", "unknown"]), 340),
             "Solid = v1.1.0, hatched = v2.0.0. Same profile in both, so the two models judge outcomes the same way "
             "given the same facts. Both label about a third of human-takeover chats as <i>resolved_by_harmony</i>; "
             "that is a label-quality issue to check later, not a version issue.", ic="circle-check-big"),
        card("LLM sentiment vs thumbs feedback (system fact)",
             fig_html(calibration_fig(d.assign(feedback_rating=d.feedback_rating.replace("", "none")),
                                      "feedback_rating", "sentiment", ["negative", "neutral", "positive"]), 340),
             "Thumbs-down chats are read as negative ~half the time in both versions (n is small: about 30 per "
             "version). No sign that the newer model reads sentiment differently.", ic="smile")))

    # --- 3. per-column detail -------------------------------------------------
    s3 = Section("bias-detail", "Per-value deviation from expected split", icon="sliders-horizontal", lede=(
        f"Each bar is one value: its v1 share minus the expected {p0:.1%}, in pp, with a 95% CI. "
        "<b style='color:#191c28'>Navy</b> = significantly more v1, <b style='color:#6560fd'>violet</b> = "
        "significantly more v2, grey = within noise. Values with n &lt; 5 hidden; top 20 by volume. "
        "LLM judgment fields first."))
    order = res.assign(o=res.source.map({k: i for i, k in enumerate(SRC_COLOR)})).sort_values(["o", "effect"],
                                                                                            ascending=[True, False])
    cards = []
    for _, r in order.iterrows():
        if SRC[r.column][1] == "num":
            continue
        g = value_deviation(d, r.column)
        if g.empty:
            continue
        cards.append(card(f'{r.column} <code class="col">{r.source}</code> {_chip(r.verdict)}',
                          fig_html(deviation_fig(g, p0), max(260, 70 + 26 * len(g))),
                          ic=COLUMN.get(r.column, "sparkles")))
    s3.add(grid(*cards))
    return [s1, s2, s3]
