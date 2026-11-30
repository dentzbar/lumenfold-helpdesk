"""Top 3 opportunities › 2 · Application access: sparse intents, two shared failure patterns.

Patterns are read from the transcript text (agent / employee / IT operator turns), not from LLM labels.
"""
import re

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from common import Section, card, fig_html, flag, grid, kpis, load_norm, table
from s05_insights import OUTCOME4, _outcome4, timeline_strip, who_line
from s06_focus_vpn import REPEAT_NOTE, REPEAT_ROW, _chat, _col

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
    a["outcome"] = _outcome4(a)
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


# ------------------------------------------------------------------ charts
def _intent_bars(a: pd.DataFrame) -> go.Figure:
    order = ["takeover only", "both", "reopen only", "neither"]
    lab = a.user_intent.str.replace("Resolve a request about ", "", regex=False)
    xt = pd.crosstab(lab, a.outcome).reindex(columns=order, fill_value=0)
    xt = xt.loc[xt.sum(axis=1).sort_values().index]
    fig = go.Figure([go.Bar(y=xt.index, x=xt[o], name=o, orientation="h", marker_color=f"rgb({OUTCOME4[o]})",
                            hovertemplate=o + ": %{x}<extra></extra>") for o in order])
    fig.update_layout(barmode="stack", legend_title_text="")
    fig.update_xaxes(title_text="conversations")
    return fig


def _pattern_bars(a: pd.DataFrame) -> go.Figure:
    g = a.groupby("kind").agg(n=("any", "size"), tk=(T, "sum"), ro=(R, "sum"))
    g = g.reindex(["A", "B", "C"])
    labels = [f"<b>Pattern {k}</b><br><span style='font-size:12px'>{KIND[k]} (n={int(r.n)})</span>"
              for k, r in g.iterrows()]
    fig = go.Figure([
        go.Bar(y=labels, x=g.tk / g.n, name="takeover", orientation="h", marker_color=f"rgb({OUTCOME4['takeover only']})",
               customdata=g.tk, hovertemplate="takeover %{x:.0%} (%{customdata})<extra></extra>"),
        go.Bar(y=labels, x=g.ro / g.n, name="reopened 7d", orientation="h", marker_color=f"rgb({OUTCOME4['reopen only']})",
               customdata=g.ro, hovertemplate="reopen %{x:.0%} (%{customdata})<extra></extra>")])
    fig.update_layout(barmode="group", legend_title_text="")
    fig.update_xaxes(tickformat=".0%", title_text="share of conversations")
    fig.update_yaxes(autorange="reversed", tickfont=dict(size=17, color="#191c28"))
    return fig


# ------------------------------------------------------------------ evidence
def _pick(df):
    return df.loc[df.conversation_content.str.len().sort_values().index[0]]


def _evidence(a: pd.DataFrame) -> str:
    x = _pick(a[(a.kind == "A") & a[T] & a.it_after_approval])
    y = _pick(a[(a.kind == "A") & a.auto_promise & a[T]])
    z = _pick(a[(a.kind == "B") & a[R] & a.closed_pending & ~a[T]])
    hl = ("Approval came through", "editor seat assigned", "assigned automatically", "mark this as resolved",
          "I've asked the board admin", "requested access", "Request sent")
    return grid(
        card("A · Approved, then IT assigns the seat by hand", _chat(x.conversation_content, hl),
             "The agent's job ends at “request sent”. After approval a human provisions the seat, which counts as a takeover.",
             ic="quote"),
        card("A · The agent promises automation that doesn't happen", _chat(y.conversation_content, hl),
             "“Assigned automatically once approved”, yet IT assigns it. The agent's knowledge describes a flow that "
             "doesn't exist.", ic="quote"),
        card("B · Closed while still pending", _chat(z.conversation_content, hl),
             "The request goes to the owner, the chat is marked resolved, nobody follows up, and the employee comes back.",
             ic="quote"))


# ------------------------------------------------------------------ intervention
def impact(a: pd.DataFrame) -> dict:
    """Expected failures: 60–90% of pattern A takeovers and 50–90% of pattern B reopens removed."""
    A, B = a[a.kind == "A"], a[a.kind == "B"]
    a_tk, b_ro = int(A[T].sum()), int((B[R] & B.closed_pending).sum())  # only reopens the flow fix can reach
    cur = int(a["any"].sum())
    return dict(n=len(a), today=cur, lo=cur - round(0.9 * a_tk + 0.9 * b_ro), hi=cur - round(0.6 * a_tk + 0.5 * b_ro),
                unit="failures")


def _plan(a: pd.DataFrame) -> str:
    A, B = a[a.kind == "A"], a[a.kind == "B"]
    fix = _col("1", "Fix the flow", "integration + agent flow", [
        ("🔌", "<b>A · Auto-provision on approval:</b> extend the existing license-assignment flow (already used "
               "for Zoom Pro) to Figma editor, Salesforce, Datadog, HubSpot seats. Approval click → seat assigned → "
               "employee notified."),
        ("🧠", "<b>Correct the knowledge:</b> the agent may say “assigned automatically” only for apps that are "
               "actually wired; otherwise it says “IT assigns it after approval, usually within X h”."),
        ("📌", "<b>B · Never close while pending:</b> keep the request open, post the approver's decision back in the "
               "thread, and nudge the approver after 24 h."),
        ("🧭", "<b>Approver lookup</b> from the org chart, not a guess; accept the employee's correction."),
    ])
    ev = _col("2", "Evaluate before shipping", "offline eval + integration test", [
        ("🗂️", "<b>≥ 50 access requests</b> across the 16 apps, phrased as seat, license, group, board, space or "
               "“can't see X”, seeded from the 120 real openers."),
        ("🧭", "<b>≥ 30 unrelated requests</b> (password reset, MFA, VPN, hardware) whose answers must not change."),
        ("🔂", "<b>3 runs each</b>; graded by rule: right approver? no false “automatic” claim? not closed while pending? Repeatability gated on the 95% CI."),
        ("🔌", "<b>Integration test:</b> simulated approval → seat assigned → notification, for each wired app."),
    ])
    rows = [("🔌 Seat requests fulfilled without IT takeover", f"{1 - A[T].mean():.0%}", "≥ 90%"),
            REPEAT_ROW,
            ("🧠 “Automatic” claims with no automation", f"{int(A.auto_promise.sum())} chats", "0"),
            ("📌 Closed while pending", f"{a.closed_pending.mean():.0%}", "0%"),
            ("🧭 Unrelated answers unchanged", "–", "≥ 95%")]
    tbl = "".join(f"<tr><td>{x}</td><td>{y}</td><td><b>{z}</b></td></tr>" for x, y, z in rows)
    a_tk, b_ro, b_tk = int(A[T].sum()), int((B[R] & B.closed_pending).sum()), int(B[T].sum())
    imp = impact(a)
    cur, lo_save, hi_save = imp["today"], imp["today"] - imp["hi"], imp["today"] - imp["lo"]
    exp = (f"<div class='plan-col'><div class='plan-h'><span class='num'>3</span><b>Expected metrics</b></div>"
           f"<table class='t mini'><thead><tr><th>metric</th><th>today</th><th>ship gate</th></tr></thead>"
           f"<tbody>{tbl}</tbody></table>"
           f"<div class='impact'><div><span class='pn'>{cur / len(a):.0%} → {(cur - hi_save) / len(a):.0%}–{(cur - lo_save) / len(a):.0%}</span>"
           f"<span class='pl'>Failure rate, application_access</span></div>"
           f"<div><span class='pn'>{cur} → {cur - hi_save}–{cur - lo_save}</span><span class='pl'>Failed conversations in the 90-day window (Jun–Aug), today → expected</span></div>"
           f"<div><span class='pn'>{a_tk} + {b_ro}</span><span class='pl'>Failures targeted: pattern A takeovers + pattern B reopens</span></div></div>"
           f"<p class='note'>Assumes 60–90% of A's {a_tk} takeovers are removed by auto-provisioning, and 50–90% of "
           f"B's {b_ro} reopens by keeping requests open with a follow-up. B's {b_tk} takeovers (owner actions) are "
           "left unchanged.</p><p class='note'>" + REPEAT_NOTE + "</p><span class='tag'>tracked after rollout</span></div>")
    return f"<div class='plan-grid'>{fix}{ev}{exp}</div>"


def _fisher(x, y) -> float:
    from scipy.stats import fisher_exact
    return fisher_exact([[int((x & y).sum()), int((x & ~y).sum())], [int((~x & y).sum()), int((~x & ~y).sum())]])[1]


def _not_worth(a: pd.DataFrame) -> str:
    """B takeovers: IT stands in for a silent owner; nothing the agent does predicts them."""
    B = a[a.kind == "B"]
    ag = B.conversation_content.apply(_agent)
    em = B.conversation_content.apply(lambda c: " ".join(m["content"] for m in c if m["actor_role"] == "employee").lower())
    feats = {"Agent opened an IT ticket": ag.str.contains(r"ticket|inc-|escalat"),
                          "Employee asked “how long?”": em.str.contains("how long"),
             "Slack channel": B.channel == "slack",
             "5+ turns": B.conversation_content.str.len() >= 5,
             "5+ turns, IT messages excluded": B.conversation_content.apply(
                 lambda c: sum(m["actor_role"] != "it_operator" for m in c)) >= 5}
    rows = "".join(f"<tr><td>{k}</td><td>{int(B[T][v].sum())}/{int(v.sum())}</td>"
                   f"<td>{int(B[T][~v].sum())}/{int((~v).sum())}</td><td>{_fisher(v, B[T]):.2f}</td></tr>"
                   for k, v in feats.items())
    tk = int(B[T].sum())
    return (f"<p><span class='badge drop'>don't act</span> <b>Pattern B's {tk} takeovers</b> ({B[T].mean():.0%}, vs "
            f"{a[a.kind == 'C'][T].mean():.0%} in pattern C, the requests matching neither A nor B, and "
            f"{a[a.kind == 'A'][T].mean():.0%} in pattern A)</p>"
            "<ul class='plan'><li>👤 The owner never appears in any pattern B transcript; in every takeover IT posts a generic "
            "“Done”, doing the owner's step.</li>"
            "<li>🔁 The agent's messages look the same with and without a takeover; nothing it does predicts one (table).</li>"
            "<li>🏢 The lever is an owner response SLA (an org process), not the agent.</li></ul>"
            "<table class='t mini'><thead><tr><th>tested</th><th>takeover if yes</th><th>if no</th><th>p (Fisher)</th></tr></thead>"
            f"<tbody>{rows}</tbody></table>")


def _robust(a: pd.DataFrame) -> str:
    rows = []
    for col, lab in (("employee_site", "office"), ("enrichment_version", "enrichment version"), ("month", "month")):
        g = a.assign(month=a.created_at.dt.strftime("%b")).groupby([col, "kind"]).agg(
            n=("any", "size"), fail=("any", "mean")).unstack("kind")
        for k, r in g.iterrows():
            rows.append({"dimension": lab, "value": k,
                         "A · seat/license fail": f"{r[('fail', 'A')]:.0%} (n={int(r[('n', 'A')])})",
                         "B · permission fail": f"{r[('fail', 'B')]:.0%} (n={int(r[('n', 'B')])})"})
    t = pd.DataFrame(rows)
    t.loc[t.dimension.duplicated(), "dimension"] = ""
    return table(t)


def build():
    a = frame()
    n, tk, ro, fail = len(a), int(a[T].sum()), int(a[R].sum()), int(a["any"].sum())
    A, B = a[a.kind == "A"], a[a.kind == "B"]
    s = Section("focus-appaccess", "Application access: approval is the easy part, fulfilment is where it breaks",
                icon="user-check", boxed=True, lede=(
                    f"<b>application_access</b> has {fail} failures in {n} conversations ({tk} takeovers, {ro} reopens), "
                    f"spread over {a.user_intent.nunique()} apps with no dominant intent. Read across apps, the "
                    f"transcripts show one shared shape: {int(a.approval.sum())} of {n} requests go to an approver, "
                    "and the failures happen <b>after</b> that hand-off."))
    s.add(who_line(a, "Anyone requesting an app seat or permission, across 16 apps and every office; pattern A hits paid-seat apps (Figma, Salesforce, Datadog, HubSpot)."))
    s.add(kpis([("app access conversations", n), ("failures", f"{fail} · {fail / n:.0%}"),
                ("apps (intents)", a.user_intent.nunique()), ("routed to an approver", f"{a.approval.mean():.0%}"),
                ("pattern A · seat/license fail", f"{A['any'].mean():.0%}"), ("pattern B · permission fail", f"{B['any'].mean():.0%}")]))
    s.add(timeline_strip(a, "application_access"))
    s.add(grid(
        card("Sparse intents…", fig_html(_intent_bars(a), 430),
             "16 apps, mostly fewer than 10 conversations each. Only Figma is big enough to stand out on its own.",
             ic="chart-column"),
        card("…but two shared patterns", fig_html(_pattern_bars(a), 430),
             f"<b>Pattern A</b> (seat or license that needs approval): {A[T].mean():.0%} takeover. <b>Pattern B</b> "
             f"(permission granted by an owner or admin): takeover is lower, but it holds {int(B[R].sum())} of the {ro} "
             "reopens. <b>Pattern C</b>: everything else. Pattern assigned from the agent's own wording.",
             ic="layers")))
    s.add(_evidence(a))
    s.add(flag(
        "<b>Root cause: the agent stops at “request sent”.</b> "
        f"<b>A</b>: after approval nothing provisions the seat, so IT does it by hand ({int(A.it_after_approval.sum())} IT "
        f"posts literally say “approval came through”), and in {int(A.auto_promise.sum())} chats the agent says "
        f"it will happen automatically (IT then assigned it in {int((A.auto_promise & A[T]).sum())}). <b>B</b>: {int(B.closed_pending.sum())} of {len(B)} chats end with a sign-off and no fulfilment in the thread; {int((B.closed_pending & B[R]).sum())} of them reopen (too few to prove the sign-off is the cause), "
        "with no follow-up loop. This is an <b>integration gap</b> (A) plus a <b>flow gap</b> "
        "(B), not missing knowledge."))
    s.add(grid(card("Intervention: close the loop after approval", _plan(a), ic="target")))
    s.add(grid(card("Not worth acting on: pattern B takeovers", _not_worth(a),
                    "Small n (49), so weak effects could be missed. Only “5+ turns” is below 0.05, and it disappears once IT's own messages are not counted. The pattern B fix above targets only its reopens.",
                    ic="circle-slash")))
    s.add(grid(card("How robust is this?", _robust(a),
                    "Pattern A fails more than B in each office and in both enrichment versions, so it is not a one-off. "
                    "<b>Sensitive:</b> the pattern split is a keyword rule on the agent's wording; n per cell is small "
                    "(&lt; 20), so treat the per-cell rates as directional. <b>B vs C:</b> a read sample shows C is mostly the same approver-routed request as B in other words, so treat B and C as one group. <b>Data note:</b> 25 of 1,000 transcripts "
                    "(2.5%, 5 here) have employee and agent roles swapped; they are kept as-is. <b>Would change the ranking:</b> evidence that seat assignment cannot be automated for these apps (no admin API or licence-pool budget), or that IT already batches the provisioning at negligible cost.", ic="scale")))
    return [s]
