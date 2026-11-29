"""Section 0: source-file parity, duplicates, enrichment-version drift."""
import json

import pandas as pd
import plotly.express as px

from theme import VERSION
from common import DATA, ROOT, Section, card, fig_html, flag, grid, kpis, load_raw, table


def _parity() -> dict:
    c = pd.read_csv(ROOT / "data" / "conversations.csv")
    j = pd.read_json(DATA, lines=True, dtype=False)

    def norm(col, v):
        if col in ("entities", "conversation_content"):
            v = json.loads(v) if isinstance(v, str) else v
            return json.dumps(v, sort_keys=True)
        if v is None or (isinstance(v, float) and pd.isna(v)) or v == "":
            return None
        try:
            return round(float(v), 6)
        except (TypeError, ValueError):
            return str(pd.Timestamp(v)) if col.endswith("_at") else str(v).strip()

    diff = {col: sum(norm(col, a) != norm(col, b) for a, b in zip(c[col], j[col])) for col in c.columns}
    return dict(rows=(len(c), len(j)), cols=list(c.columns) == list(j.columns),
                order=bool((c.conversation_id.values == j.conversation_id.values).all()),
                diff_cols=[k for k, v in diff.items() if v])


def build() -> Section:
    raw = load_raw()
    p = _parity()
    n_dup = int(raw.conversation_id.duplicated().sum())
    dup = raw[raw.conversation_id.duplicated(keep=False)]
    varying = [c for c in raw.columns
               if dup.groupby("conversation_id")[c].apply(lambda s: s.astype(str).nunique() > 1).any()]

    s = Section("integrity", "Data integrity", icon="shield-check", lede=
                "Before any analysis: are the two files the same, are rows unique, and is the enrichment consistent over time?")
    s.add(kpis([("rows", f"{len(raw):,}"), ("unique conversations", f"{raw.conversation_id.nunique():,}"),
                ("duplicate rows", n_dup), ("enrichment versions", raw.enrichment_version.nunique())]))

    parity_ok = p["cols"] and p["order"] and not p["diff_cols"]
    s.add(grid(card(
        "CSV vs JSONL",
        f"<p>Rows {p['rows'][0]} vs {p['rows'][1]} · same columns: {p['cols']} · same order: {p['order']} · "
        f"columns with value differences after normalising types: <b>{p['diff_cols'] or 'none'}</b></p>",
        "<b>Identical content.</b> We use the JSONL because <code>entities</code> and the transcript arrive parsed."
        if parity_ok else "<b>Files differ.</b> Check before proceeding.", ic="files",
    ), card(
        "Duplicate conversation_ids",
        f"<p>{n_dup} conversations appear twice. Within a pair, only <b>{', '.join(varying)}</b> differ.</p>",
        "These are re-enrichments of the same conversation, not repeat contacts. "
        "<b>Kept the latest evaluation</b> so counts are not inflated.", ic="copy",
    )))

    xt = pd.crosstab(raw.category, raw.enrichment_version).reset_index()
    weekly = (raw.assign(week=raw.created_at.dt.to_period("W").dt.start_time)
                 .groupby(["week", "enrichment_version"]).size().reset_index(name="n"))
    fig = px.bar(weekly, x="week", y="n", color="enrichment_version", color_discrete_map=VERSION, title="Conversations per week by enrichment version")
    cut = raw.loc[raw.enrichment_version == "2.0.0", "created_at"].min()
    s.add(flag(f"<b>Taxonomy break on {cut:%Y-%m-%d}.</b> Enrichment v1.1.0 (Claude 3.5 Haiku) and v2.0.0 "
               "(Claude Sonnet 4.5) use different category labels with almost no overlap. Any trend by "
               "<code>category</code> across that date is an artefact. Map both to a common taxonomy before comparing."))
    s.add(grid(card("Volume by version", fig_html(fig), ic="chart-column"),
               card("Category × enrichment version", table(xt),
                    "Same underlying topics, renamed (e.g. <i>Account &amp; Login</i> → <i>Identity &amp; Authentication</i>).", ic="git-branch")))
    return s
