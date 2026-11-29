"""Normalise enrichment v1.1.0 labels to the v2.0.0 taxonomy.

Rule per v1 sub_category: a list of allowed v2 sub_categories.
- One candidate  -> 1:1 rename.
- Several        -> pick the candidate that v2 uses most for the same `user_intent`
                    (intent strings are shared across versions); fall back to the first.
Plus one fix inside v2 itself: "Express frustration" is split complaint/other in v2 -> complaint.
Category is then read from the v2 hierarchy (every v2 sub_category sits under exactly one category).
"""
import pandas as pd

V, V1, V2 = "enrichment_version", "1.1.0", "2.0.0"

SUB_CANDIDATES = {
    "app_access": ["application_access", "mailbox_access"],
    "email_group": ["distribution_list"],
    "login_issue": ["sso_login", "account_lockout"],
    "multi_factor_auth": ["mfa"],
    "password_reset": ["password_reset"],
    "vpn_client": ["vpn"],
    "hardware": ["device_issue", "hardware_request"],
    "printer": ["printing"],
    "complaint": ["complaint"],
    "general": ["other"],
    "chat_app": ["messaging"],
    "licensing": ["license_request"],
    "software": ["software_install"],
}
COMPLAINT_INTENT = "Express frustration"


def v2_hierarchy(d: pd.DataFrame) -> dict:
    g = d[d[V] == V2].groupby("sub_category").category.agg(lambda s: s.mode().iat[0])
    return g.to_dict()


def _intent_pref(d: pd.DataFrame) -> pd.DataFrame:
    """Counts of v2 sub_category per user_intent."""
    v2 = d[d[V] == V2]
    return pd.crosstab(v2.user_intent, v2.sub_category)


def apply(d: pd.DataFrame) -> pd.DataFrame:
    d = d.copy()
    pref = _intent_pref(d)
    cat_of = v2_hierarchy(d)

    def map_row(r):
        if r.user_intent == COMPLAINT_INTENT:
            return "complaint", "v2 fix" if r[V] == V2 and r.sub_category != "complaint" else (
                "1:1" if r[V] == V1 else "native")
        if r[V] == V2:
            return r.sub_category, "native"
        cands = SUB_CANDIDATES[r.sub_category]
        if len(cands) == 1:
            return cands[0], "1:1"
        if r.user_intent in pref.index:
            row = pref.loc[r.user_intent, [c for c in cands if c in pref.columns]]
            if row.sum() > 0:
                return row.idxmax(), "split by intent"
        return cands[0], "split → default"

    m = d.apply(map_row, axis=1, result_type="expand")
    d["sub_category_norm"], d["map_rule"] = m[0], m[1]
    d["category_norm"] = d.sub_category_norm.map(cat_of)
    return d


def intent_agreement(d: pd.DataFrame) -> pd.DataFrame:
    """Per v1 sub_category: share of rows whose intent is seen in v2 under the mapped sub (evidence check)."""
    v2 = d[d[V] == V2]
    seen = v2.groupby("user_intent").sub_category.agg(set)
    v1 = d[d[V] == V1].copy()
    v1["has_evidence"] = v1.user_intent.isin(seen.index)
    v1["agree"] = v1.apply(lambda r: r.has_evidence and r.sub_category_norm in seen[r.user_intent]
                           if r.has_evidence else False, axis=1)
    if "Express frustration" in seen.index:  # v2 itself is split; count complaint as agreeing
        v1.loc[v1.user_intent == COMPLAINT_INTENT, "agree"] = True
    g = v1.groupby(["category", "sub_category"]).agg(
        n=("agree", "size"), evidence=("has_evidence", "mean"), agree=("agree", "sum"),
        evidence_n=("has_evidence", "sum"))
    g["agreement"] = g.agree / g.evidence_n.where(g.evidence_n > 0)
    return g.reset_index()
