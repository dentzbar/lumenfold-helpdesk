"""Transcript rules for application_access, used by Insights › Don't act (s10). Not a top-3 finding.

Patterns are read from the transcript text (agent / employee / IT operator turns), not from LLM labels.
"""
import numpy as np
import pandas as pd

from common import load_norm

SUB = "application_access"
T, R = "human_takeover", "reopened_within_7d"
KIND = {"A": "seat / license after approval", "B": "permission via owner / admin", "C": "other"}


def _agent(c):
    return " ".join(m["content"] for m in c if m["actor_role"] == "agent").lower()


def _op(c):
    return " ".join(m["content"] for m in c if m["actor_role"] == "it_operator").lower()


def _last_agent(c):
    a = [m["content"].lower() for m in c if m["actor_role"] == "agent"]
    return a[-1] if a else ""


def frame() -> pd.DataFrame:
    d = load_norm()
    a = d[d.sub_category_norm.eq(SUB) & ~d.is_incident].copy()
    a["any"] = a[T] | a[R]
    ag = a.conversation_content.apply(_agent)
    op = a.conversation_content.apply(_op)
    a["approval"] = ag.str.contains(r"approv|requested|request sent|asked the|i've asked|owner|lead|manager|maintainer|admin")
    a["kind"] = np.select(
        [ag.str.contains(r"seat|license"),
         ag.str.contains(r"owner|admin|maintainer|project lead|re-add|restore|add you|added once|grant|access from")],
        ["A", "B"], "C")
    a["auto_promise"] = ag.str.contains(r"automatically|once approved")
    a["it_after_approval"] = op.str.contains("approval came through")
    a["closed_pending"] = a.conversation_content.apply(_last_agent).str.contains(
        r"mark this as resolved|anything else|glad to help|just message me") & a.approval & ~a[T]  # IT already fulfilled = not pending
    return a
