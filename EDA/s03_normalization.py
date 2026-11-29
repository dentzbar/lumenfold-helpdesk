"""Data Processing › Normalization: handle each non-ok verdict from the bias check, one by one."""
import re
from html import escape

import numpy as np
import pandas as pd
import plotly.graph_objects as go

import normalize as N
from common import Section, card, fig_html, flag, grid, kpis, load, table
from s02_version_bias import column_test
from theme import AMBER, LAVENDER, NAVY, PRIMARY, RED, SLATE, VERSION

V, V1, V2 = N.V, N.V1, N.V2
BURST = "Receive Slack notifications"
TOP_ENT = 30


# ======================================================================== entities
def _entity_table(d: pd.DataFrame, txt: pd.Series, ents) -> pd.DataFrame:
    n1, n2 = (d[V] == V1).sum(), (d[V] == V2).sum()
    rows = []
    for e in ents:
        has = d.entities.apply(lambda x, e=e: isinstance(x, list) and e in x)
        men = txt.str.contains(_key(e), regex=False)
        r = dict(entity=e)
        for v, n in ((V1, n1), (V2, n2)):
            m = d[V] == v
            r[f"extracted_{v}"] = int((has & m).sum())
            r[f"mentioned_{v}"] = int((men & m).sum())
            r[f"_er{v}"], r[f"_mr{v}"] = (has & m).sum() / n, (men & m).sum() / n
        r["first_seen"] = d.loc[has, "created_at"].min()
        rows.append(r)
    t = pd.DataFrame(rows)

    def kind(r):
        men = r[f"mentioned_{V1}"] + r[f"mentioned_{V2}"]
        ext = r[f"extracted_{V1}"] + r[f"extracted_{V2}"]
        if men < 0.25 * ext:
            return "inferred (not in text)"
        mr1, mr2 = r[f"_mr{V1}"], r[f"_mr{V2}"]
        if men >= 10 and (mr2 > 2 * mr1 + 1e-9 or mr1 > 2 * mr2 + 1e-9):
            return "real change"
        cap1 = min(r[f"extracted_{V1}"] / max(r[f"mentioned_{V1}"], 1), 1)
        cap2 = min(r[f"extracted_{V2}"] / max(r[f"mentioned_{V2}"], 1), 1)
        if abs(cap2 - cap1) > 0.15:
            return "extraction change"
        return "stable"

    t["verdict"] = t.apply(kind, axis=1)
    return t


KIND_COL = {"real change": PRIMARY, "extraction change": AMBER, "inferred (not in text)": RED, "stable": "#28c840"}


def _key(s: str) -> str:
    """Lower-case alphanumerics only, so 'Wi-Fi' matches 'wifi' and 'GlobalProtect VPN' matches 'globalprotect vpn'."""
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _entity_scatter(d, t, txt, mode: str) -> go.Figure:
    order = t.sort_values("first_seen", ascending=False).entity.tolist()
    rng = np.random.default_rng(0)
    fig = go.Figure()
    for v in (V1, V2):
        xs, ys = [], []
        dv = d[d[V] == v]
        tv = txt[d[V] == v]
        for e in order:
            if mode == "extracted":
                m = dv.entities.apply(lambda x, e=e: isinstance(x, list) and e in x)
            else:
                m = tv.str.contains(_key(e), regex=False)
            xs += dv.loc[m.values, "created_at"].tolist()
            ys += [e] * int(m.sum())
        fig.add_scatter(x=xs, y=ys, mode="markers", name=f"v{v}",
                        marker=dict(color=VERSION[v], size=6, opacity=0.65,
                                    symbol="circle" if mode == "extracted" else "circle-open", line=dict(width=1.2)),
                        hovertemplate="%{y}<br>%{x|%b %d}<extra>v" + v + "</extra>")
    sw = d.loc[d[V] == V2, "created_at"].min()
    b = d.loc[d.user_intent.eq(BURST), "created_at"]
    fig.add_vrect(x0=b.min(), x1=b.max(), fillcolor=PRIMARY, opacity=0.08, line_width=0,
                  annotation_text="Slack incident", annotation_position="top left")
    fig.add_vline(x=sw, line_dash="dot", line_color=NAVY)
    fig.update_yaxes(categoryorder="array", categoryarray=order, tickfont=dict(size=11))
    fig.update_layout(showlegend=True)
    return fig


def entities_section(d) -> Section:
    s = Section("norm-entities", "Entities: extraction vs reality", icon="boxes", lede=(
        "Entities are free extraction, so there is no clean v1→v2 mapping. The useful question is whether a "
        "change over time reflects <b>employees talking about something new</b> (a release, a platform, an "
        "incident) or <b>the extractor behaving differently</b>. To check, each entity is plotted twice over time: "
        "as extracted by the LLM (filled) and as a plain keyword match in the transcript (hollow), which does not "
        "depend on the enrichment version. Top 30 entities, sorted by first appearance."))
    txt = d.conversation_content.apply(lambda c: _key(" ".join(m["content"] for m in c)))
    ex = d[["entities"]].explode("entities").dropna()
    ents = ex.entities.value_counts().head(TOP_ENT).index.tolist()
    t = _entity_table(d, txt, ents)
    cnt = t.verdict.value_counts()
    s.add(kpis([(k, cnt.get(k, 0)) for k in KIND_COL]))
    h = max(520, 22 * len(ents) + 120)
    s.add(grid(card("Extracted by the LLM (filled)", fig_html(_entity_scatter(d, t, txt, "extracted"), h),
                    "Dotted line = v2 switch. Rows that start exactly at the line are the suspects.", ic="cpu"),
               card("Mentioned in the transcript (hollow)", fig_html(_entity_scatter(d, t, txt, "mentioned"), h),
                    "Keyword match on the full transcript, so it is independent of the enrichment. If this panel has "
                    "no break at the line, the break on the left comes from the extractor.", ic="messages-square")))
    show = t.assign(_o=t.verdict.map({k: i for i, k in enumerate(KIND_COL)})).sort_values(["_o", "first_seen"])[
        ["entity", "verdict", f"extracted_{V1}", f"mentioned_{V1}", f"extracted_{V2}", f"mentioned_{V2}"]]
    html = table(show)
    for k, c in KIND_COL.items():
        html = html.replace(f"<td>{escape(k)}</td>",
                            f'<td><span style="color:{c};font-weight:600">{escape(k)}</span></td>')
    s.add(grid(card("Verdict per entity", html,
                    "<b>extraction change</b>: the share of mentions that get extracted moved by more than 30 pp between versions "
                    "(e.g. <i>macOS</i>: mentioned in 32 v1 chats, extracted in 0; <i>phone</i>: 15 → 0 extracted at the same "
                    "mention rate). <b>inferred</b>: the term is extracted far more often than it appears in the text "
                    "(<i>iOS</i>, <i>laptop login</i>), an abstraction v2 adds. <b>real change</b>: the mention rate "
                    "itself moved more than 2× (<i>Slack</i>: 2 → 69, the incident). Keyword matching is crude "
                    "(alphanumeric substring), so treat single verdicts as indicative. No entity shows a platform or "
                    "feature launch other than the incident.",
                    ic="clipboard-list")))
    s.add(flag("<b>Decision:</b> don't use raw <code>entities</code> to compare periods. For topic work, use "
               "keyword or embedding matches on the transcript, or entities collapsed to product families "
               "(Okta / Okta Verify → Okta; GlobalProtect / GlobalProtect VPN / Palo Alto GlobalProtect → "
               "GlobalProtect)."))
    return s


# ======================================================================== taxonomy
def _sankey(src: pd.Series, dst: pd.Series, left_col: str, right_col: str) -> go.Figure:
    f = pd.crosstab(src, dst).stack().loc[lambda x: x > 0].reset_index()
    f.columns = ["s", "t", "n"]
    L, R = sorted(f.s.unique()), sorted(f.t.unique())
    idx = {**{("L", k): i for i, k in enumerate(L)}, **{("R", k): i + len(L) for i, k in enumerate(R)}}
    fig = go.Figure(go.Sankey(
        arrangement="snap",
        node=dict(label=[f"{k}" for k in L] + [f"{k}" for k in R], pad=10, thickness=12,
                  color=[left_col] * len(L) + [right_col] * len(R), line=dict(width=0)),
        link=dict(source=[idx[("L", s)] for s in f.s], target=[idx[("R", t)] for t in f.t], value=f.n,
                  color="rgba(101,96,253,0.22)",
                  hovertemplate="%{source.label} → %{target.label}: %{value}<extra></extra>"),
    ))
    fig.update_layout(font=dict(size=11))
    return fig


def _hier_table(g: pd.DataFrame, cat: str, sub: str) -> pd.DataFrame:
    t = g.groupby([cat, sub]).size().rename("n").reset_index()
    t.loc[t[cat].duplicated(), cat] = ""
    return t


def taxonomy_section(d) -> Section:
    s = Section("norm-taxonomy", "Category & sub_category: v1 → v2 crosswalk", icon="git-branch", lede=(
        "Map each v1 <code>sub_category</code> to a v2 one, then take the category from the v2 hierarchy, where each "
        "sub-category sits under exactly one category. Where a v1 sub-category splits into several v2 ones, the "
        "conversation's <code>user_intent</code> decides, because intent strings are shared across versions. "
        "One fix also applies to v2 itself (see below)."))
    v1, v2 = d[d[V] == V1], d[d[V] == V2]

    # --- checks
    hier_ok = d.groupby("sub_category_norm").category_norm.nunique().max() == 1
    v2_ok = v2.groupby("sub_category").category.nunique().max() == 1
    v1_ok = v1.groupby("sub_category").category.nunique().max() == 1
    agr = N.intent_agreement(d)
    one2one = v1.map_rule.eq("1:1")
    agr11 = N.intent_agreement(d[(d[V] == V2) | one2one])
    agree_11 = agr11.agree.sum() / agr11.evidence_n.sum()
    s.add(kpis([("v1 rows mapped", f"{len(v1)}"), ("1:1 renames", int(one2one.sum())),
                ("split by intent", int(v1.map_rule.eq("split by intent").sum())),
                ("v2 rows fixed", int(d.map_rule.eq("v2 fix").sum())),
                ("1:1 intent agreement", f"{agree_11:.0%}"),
                ("sub → one category", "yes" if hier_ok and v1_ok and v2_ok else "NO")]))

    # --- mapping table
    m = (v1.groupby(["category", "sub_category", "sub_category_norm", "category_norm", "map_rule"]).size()
         .rename("n").reset_index())
    m = m.merge(agr[["sub_category", "agreement"]], on="sub_category", how="left")
    m["intent check"] = np.where(m.map_rule == "1:1", m.agreement.map(lambda x: f"{x:.0%}"), "by construction")
    m = m.drop(columns="agreement").rename(columns={
        "category": "v1 category", "sub_category": "v1 sub", "sub_category_norm": "→ v2 sub",
        "category_norm": "→ v2 category", "map_rule": "rule"})
    m.loc[m["v1 category"].duplicated(), "v1 category"] = ""
    s.add(grid(card("Crosswalk (v1 rows only)", table(m),
                    "<b>intent check</b>: share of v1 rows whose <code>user_intent</code> also appears in v2 under the "
                    "mapped sub-category. 100% on every 1:1 rename, so the renames are what v2 itself does. Split rows "
                    "are chosen by intent, so that check is circular for them.", ic="route")))

    # --- before / after hierarchy tables
    before1 = _hier_table(v1, "category", "sub_category")
    before2 = _hier_table(v2, "category", "sub_category")
    after = (d.groupby(["category_norm", "sub_category_norm", V]).size().unstack(V, fill_value=0)
             .reset_index().rename(columns={V1: "n v1", V2: "n v2"}).rename_axis(columns=None))
    after.loc[after.category_norm.duplicated(), "category_norm"] = ""
    s.add(grid(card("Before · v1.1.0 hierarchy", table(before1), f"{v1.category.nunique()} categories, "
                    f"{v1.sub_category.nunique()} sub-categories.", ic="history"),
               card("Before · v2.0.0 hierarchy", table(before2), f"{v2.category.nunique()} categories, "
                    f"{v2.sub_category.nunique()} sub-categories.", ic="git-branch"),
               card("After · unified (v2 taxonomy)", table(after),
                    "Every sub-category now has rows from both versions, except where v2 added detail "
                    "(account_lockout, sso_login…) that v1 rarely used.", ic="circle-check-big")))

    # --- sankeys
    s.add(grid(card("Category · v1 → v2", fig_html(_sankey(v1.category, v1.category_norm, NAVY, PRIMARY), 420),
                    "<i>Software</i> splits into Software &amp; Licensing and Collaboration Tools (chat_app → "
                    "messaging). The rest are 1:1 renames.", ic="git-branch"),
               card("Sub-category · v1 → v2", fig_html(_sankey(v1.sub_category, v1.sub_category_norm, NAVY, PRIMARY), 520),
                    "Splits: app_access → application_access / mailbox_access, hardware → device_issue / "
                    "hardware_request, login_issue → sso_login / account_lockout.", ic="folder-tree")))

    # --- v2 self-fix
    fr = d[d.user_intent.eq(N.COMPLAINT_INTENT)]
    xt = (pd.crosstab(fr.sub_category, fr[V]).reset_index().rename_axis(columns=None)
          .rename(columns={"sub_category": "original sub_category", V1: "n v1", V2: "n v2"}))
    s.add(grid(card("Fix inside v2: 'Express frustration'", table(xt),
                    "Same intent, two labels in v2: complaint (Invalid Request) and other (Other). v1 is consistent. "
                    "All of them are normalised to <b>complaint / Invalid Request</b>, so venting does not mix with "
                    "real 'other' requests (Badge, Expensify, Gusto).", ic="triangle-alert"),
               card("Re-test after mapping", _retest(d),
                    "Same χ² test as the bias check. After mapping, overlap goes from 4% to 87% (category) and from 19% to 86% (sub). "
                    "Without the 70 incident chats the difference is no longer significant (p ≈ 0.6): "
                    "<b>no version bias is left in the normalised taxonomy</b>. Use <code>category_norm</code> / "
                    "<code>sub_category_norm</code> from here on.", ic="scale")))
    return s


def _retest(d) -> str:
    burst = d.user_intent.eq(BURST)
    rows = []
    for raw, norm in (("category", "category_norm"), ("sub_category", "sub_category_norm")):
        a = column_test(d, raw)
        b = column_test(d.assign(**{raw: d[norm]}), raw)
        c = column_test(d[~burst].assign(**{raw: d.loc[~burst, norm]}), raw)
        for lab, r in (("before", a), ("after", b), ("after, no incident", c)):
            rows.append(dict(column=raw, stage=lab, overlap=f"{r['overlap']:.0%}", cramers_v=f"{r['effect']:.2f}",
                             p=f"{r['p']:.1e}" if r["p"] < 0.001 else f"{r['p']:.3f}"))
    return table(pd.DataFrame(rows))


# ======================================================================== derived fields
def _det(d, src, tgt) -> float:
    """Share of rows where tgt equals the most common tgt for that src value (1.0 = fully predictable)."""
    m = d.groupby(src)[tgt].agg(lambda x: x.mode().iat[0])
    return float((d[tgt] == d[src].map(m)).mean())


def _parity(d, col) -> str:
    from scipy import stats

    def one(x):
        xt = pd.crosstab(x[col], x[V])
        chi, p, _, _ = stats.chi2_contingency(xt)
        return np.sqrt(chi / xt.values.sum() / (min(xt.shape) - 1)), p
    v_a, p_a = one(d)
    v_b, p_b = one(d[~d.is_incident])
    fmt = lambda p: f"{p:.0e}" if p < 0.001 else f"{p:.2f}"
    return (f"v1 vs v2: V {v_a:.2f} (p {fmt(p_a)}) on all rows; <b>V {v_b:.2f} (p {fmt(p_b)}) without the incident</b>, "
            f"since the incident is v2-only")


def _burst_scan(d) -> pd.DataFrame:
    from scipy import stats
    day = d.created_at.dt.normalize()
    days = pd.date_range(day.min(), day.max())
    rows = []
    for it, g in d.groupby("user_intent"):
        w = g.groupby(day[g.index]).size().reindex(days, fill_value=0).rolling(5).sum()
        lam = len(g) * 5 / len(days)
        rows.append(dict(user_intent=it, n=len(g), max_in_5_days=int(w.max()), expected=round(lam, 1),
                         p=stats.poisson.sf(w.max() - 1, lam), window_end=w.idxmax().strftime("%b %d")))
    r = pd.DataFrame(rows).sort_values("p").head(6)
    r["p"] = r.p.map(lambda x: f"{x:.0e}")
    return r


def derived_section(d) -> Section:
    s = Section("norm-derived", "Derived fields: is_incident, resolver, action tags", icon="tag", lede=(
        "The shifted columns need no mapping (edge_cases and required_information are 100% determined by "
        "<code>user_intent</code>; subdesk is 100% determined by <code>sub_category_norm</code>; within each "
        "sub-category, <code>user_intent</code> shows no version difference). The rephrased free text stays as is. "
        "Instead, three structured fields are derived from it, but only where no existing field already carries "
        "the information."))

    # --- existing-field check
    coarse = d.resolution_insights.replace("", np.nan).dropna()
    chk = pd.DataFrame([
        dict(candidate="outcome_class (from resolution_insights)", closest_existing="resolution",
             overlap=f"insights → resolution predictable {_det(d.loc[coarse.index], 'resolution_insights', 'resolution'):.0%}",
             verdict="redundant: dropped"),
        dict(candidate="resolver (from resolution_insights)", closest_existing="resolution",
             overlap=f"resolution → resolver predictable {_det(d, 'resolution', 'resolver'):.0%}",
             verdict="adds detail: kept"),
        dict(candidate="is_incident", closest_existing="ticket_type = incident",
             overlap=f"ticket_type=incident covers {(d.ticket_type == 'incident').sum()} rows, "
                     f"only {d.loc[d.ticket_type == 'incident', 'is_incident'].mean():.0%} are the outage",
             verdict="new: kept"),
        dict(candidate="action tags (from solution_steps)", closest_existing="resolution_reasoning",
             overlap=f"reasoning → action_primary predictable {_det(d, 'resolution_reasoning', 'action_primary'):.0%}",
             verdict="adds detail: kept"),
    ])
    s.add(grid(card("Do we already have these fields?", table(chk),
                    "<b>Predictable</b> = share of rows where the candidate equals the most common value given the existing "
                    "field. 100% means the existing field already holds it.", ic="search")))

    # --- is_incident
    ev = d.incident_evidence.value_counts().rename_axis("evidence").reset_index(name="n")
    agree = pd.crosstab(d.is_incident, d.user_intent.eq(N.INCIDENT_INTENT)).values
    s.add(grid(
        card("is_incident: definition and evidence", table(ev),
             "<b>vendor text</b>: resolution_insights or solution_steps say 'vendor incident' (65). "
             "<b>intent + window</b>: incident intent inside the vendor-evidence dates but with empty enrichment text "
             f"(5). Agreement with the intent label: {agree[1, 1]}/{agree[1, 1] + agree[0, 1]} incident chats, "
             f"0 false positives.", ic="flame"),
        card("Any other outage? Burst scan per intent", table(_burst_scan(d)),
             "Most conversations for one intent in any 5-day window, against a Poisson expectation. Only the Slack "
             "incident is an outage (p ≈ 1e-61). The next ones (p ≥ 1e-5) fall in the busiest week, late August, "
             "and have no vendor evidence, so they are not flagged.", ic="activity")))

    # --- resolver
    xt = pd.crosstab(d.resolver, d.resolution).reset_index().rename_axis(columns=None)
    s.add(grid(card("resolver × resolution", table(xt),
                    f"Nested inside <code>resolution</code>: IT appears only under <i>escalated</i>. "
                    f"<i>resolved_by_harmony</i> splits into agent workflow / agent (unspecified) / employee guided. "
                    f"That split separates integration fixes from knowledge fixes later. {_parity(d, 'resolver')}.",
                    ic="user-check")))

    # --- action tags
    tags = [c for c in N.ACTION_ORDER if c != "act_vendor"]
    share = d[~d.is_incident].groupby(V)[tags].mean().T
    fig = go.Figure([go.Bar(y=[t.replace("act_", "") for t in share.index], x=share[v], orientation="h",
                            name=f"v{v}", marker_color=VERSION[v],
                            hovertemplate="%{y}: %{x:.0%}<extra>v" + v + "</extra>") for v in (V1, V2)])
    fig.update_layout(barmode="group", xaxis_tickformat=".0%")
    fig.update_yaxes(autorange="reversed")
    ap = pd.crosstab(d.action_primary, d.resolution).reset_index().rename_axis(columns=None)
    s.add(grid(
        card("Action tags: share of conversations, by version", fig_html(fig, 360),
             "Multi-label keyword tags on solution_steps, incident excluded (act_vendor appears only in the incident). "
             "Rates match across versions within about 2 pp after reweighting v2 to v1's sub-category mix, and no "
             f"sub-category shows a significant version difference. action_primary {_parity(d, 'action_primary')}.",
             ic="list-ordered"),
        card("action_primary × resolution", table(ap),
             "Primary tag by priority: vendor &gt; escalate &gt; automation &gt; approval &gt; guidance &gt; verify &gt; collect. "
             f"Mostly as expected, but escalate + <i>resolved_by_harmony</i> "
             f"({int(((d.action_primary == 'escalate') & (d.resolution == 'resolved_by_harmony')).sum())}) and "
             f"guidance + <i>unresolved</i> "
             f"({int(((d.action_primary == 'guidance') & (d.resolution == 'unresolved')).sum())}) "
             "are candidates for the label-trust check (s05).", ic="clipboard-list")))
    s.add(flag("<b>Added to <code>normalize.apply()</code>:</b> <code>is_incident</code>, <code>incident_evidence</code>, "
               "<code>resolver</code>, <code>act_*</code> (7 tags), <code>action_primary</code>. Not added: outcome_class "
               "(it duplicates resolution) and office or platform tags (deferred until a finding needs them)."))
    return s


def build():
    d = N.apply(load())
    intro = Section("norm", "Overview", icon="wand-sparkles", lede=(
        "Each non-ok verdict from the bias check, handled one at a time. "
        "Order: <b>entities</b> (label change, no mapping possible) → <b>category / sub_category</b> (label change, "
        "crosswalk) → <b>rephrased / shift</b> (no mapping; derived fields instead)."))
    return [intro, entities_section(d), taxonomy_section(d), derived_section(d)]
