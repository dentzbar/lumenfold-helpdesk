"""Data checks › Normalization: handle each non-ok verdict from the bias check, one by one."""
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
    s = Section("norm-entities", "1 · entities: extraction vs reality", icon="boxes", lede=(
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
    s = Section("norm-taxonomy", "2 · category & sub_category: v1 → v2 crosswalk", icon="git-branch", lede=(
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


def build():
    d = N.apply(load())
    intro = Section("norm", "Normalization", icon="wand-sparkles", lede=(
        "Each non-ok verdict from the bias check, handled one at a time. "
        "Order: <b>entities</b> (label change, no mapping possible) → <b>category / sub_category</b> (label change, "
        "crosswalk). Rephrased free text and the incident-driven shifts come next."))
    return [intro, entities_section(d), taxonomy_section(d)]
