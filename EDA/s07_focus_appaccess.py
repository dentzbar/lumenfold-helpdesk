"""Top 3 opportunities › 2 · Application access: sparse intents, one clear failure pattern (seats and licenses).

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
    hl = ("Approval came through", "editor seat assigned", "assigned automatically", "mark this as resolved",
          "I've asked the board admin", "requested access", "Request sent")
    return grid(
        card("A · Approved, then IT assigns the seat by hand", _chat(x.conversation_content, hl),
             "The agent's job ends at “request sent”. After approval a human provisions the seat, which counts as a takeover.",
             ic="quote"),
        card("A · The agent promises automation that doesn't happen", _chat(y.conversation_content, hl),
             "“Assigned automatically once approved”, yet IT assigns it. The agent's knowledge describes as automatic a step that "
             "IT carries out by hand.", ic="quote"))


# ------------------------------------------------------------------ intervention
def impact(a: pd.DataFrame) -> dict:
    """Expected pattern A failures: 60–90% of its takeovers removed by assigning the seat on approval."""
    A = a[a.kind == "A"]
    tk, cur = int(A[T].sum()), int(A["any"].sum())
    return dict(n=len(A), today=cur, lo=cur - round(0.9 * tk), hi=cur - round(0.6 * tk), unit="failures")


def _plan(a: pd.DataFrame) -> str:
    A = a[a.kind == "A"]
    fix = _col("1", "Fix the flow", "integration + knowledge correction", [
        ("🔌", "<b>Auto-provision on approval:</b> extend the existing license-assignment flow (already used "
               "for Zoom Pro) to Figma editor, Salesforce, Datadog seats. Approval click → seat assigned → "
               "employee notified."),
        ("🧠", "<b>Correct the knowledge:</b> the agent may say “assigned automatically” only for apps that are "
               "actually wired; otherwise it says “IT assigns it after approval, usually within X h”."),
        ("🧭", "<b>Approver lookup</b> from the org chart, not a guess; accept the employee's correction."),
    ])
    ev = _col("2", "Evaluate before shipping", "offline eval + integration test", [
        ("🗂️", "<b>≥ 50 seat and license requests</b>, seeded from the 31 real openers."),
        ("🧭", "<b>≥ 30 other requests</b> (owner or admin permissions, password reset, MFA, VPN, hardware) whose answers must not change."),
        ("🔂", "<b>3 runs each</b>; graded by rule: right approver? no false “automatic” claim? Repeatability gated on the 95% CI."),
        ("🔌", "<b>Integration test:</b> simulated approval → seat assigned → notification, for each wired app."),
    ])
    rows = [("🔌 Seat requests fulfilled without IT takeover", f"{1 - A[T].mean():.0%}", "≥ 90%"),
            REPEAT_ROW,
            ("🧠 “Automatic” claims with no automation", f"{int(A.auto_promise.sum())} chats", "0"),
            ("🧭 Unrelated answers unchanged", "–", "≥ 95%")]
    tbl = "".join(f"<tr><td>{x}</td><td>{y}</td><td><b>{z}</b></td></tr>" for x, y, z in rows)
    imp = impact(a)
    nA, cur, lo, hi = imp["n"], imp["today"], imp["lo"], imp["hi"]
    exp = (f"<div class='plan-col'><div class='plan-h'><span class='num'>3</span><b>Expected metrics</b></div>"
           f"<table class='t mini'><thead><tr><th>metric</th><th>today</th><th>ship gate</th></tr></thead>"
           f"<tbody>{tbl}</tbody></table>"
           f"<div class='impact'><div><span class='pn'>{cur / nA:.0%} → {lo / nA:.0%}–{hi / nA:.0%}</span>"
           "<span class='pl'>Failure rate, seat and license requests</span></div>"
           f"<div><span class='pn'>{cur} → {lo}–{hi}</span><span class='pl'>Failed seat and license requests in the 90-day window (Jun–Aug), today → expected</span></div>"
           f"<div><span class='pn'>{int(a['any'].sum())} → {int(a['any'].sum()) - cur + lo}–{int(a['any'].sum()) - cur + hi}</span><span class='pl'>All application_access failures</span></div></div>"
           "<p class='note'>Assumes 60–90% of these takeovers are removed by assigning the seat on approval; the range is an "
           "assumption, not measured.</p><p class='note'>" + REPEAT_NOTE + "</p><span class='tag'>tracked after rollout</span></div>")
    return f"<div class='plan-grid'>{fix}{ev}{exp}</div>"


def _note_bc(a: pd.DataFrame) -> str:
    """Patterns B and C: one approver-routed group, kept as a supporting note."""
    o = a[a.kind != "A"]
    return (f"<p><span class='badge drop'>don't act</span> <b>Other approver-routed requests (patterns B and C): {len(o)} chats, "
            f"{int(o['any'].sum())} failures ({o['any'].mean():.0%})</b></p><ul class='plan'>"
            f"<li><span class='em'>👤</span><span>{int(o[T].sum())} takeovers ({o[T].mean():.0%}): no owner speaks in the "
            "transcripts, and IT fulfils the request. In B we found nothing the agent does that predicts it.</span></li>"
            f"<li><span class='em'>📌</span><span>{int(o.closed_pending.sum())} chats end with a sign-off and no fulfilment; only "
            f"{int((o.closed_pending & o[R]).sum())} of them reopen, too few to act on.</span></li></ul>")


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
    s = Section("focus-appaccess", "Application access: seats are approved, then IT assigns them by hand",
                icon="user-check", boxed=True, lede=(
                    f"<b>application_access</b> has {fail} failures in {n} conversations ({tk} takeovers, {ro} reopens), "
                    f"spread over {a.user_intent.nunique()} apps with no dominant intent. Read across apps, the "
                    f"transcripts show one shared shape: {int(a.approval.sum())} of {n} requests go to an approver, "
                    "and one kind clearly fails after it: <b>paid seats and licenses</b> ("
                    f"{len(A)} chats, {int(A['any'].sum())} failures)."))
    s.add(who_line(A, "Anyone requesting a paid seat or license, mostly Figma (24), then Datadog (4) and Salesforce (3). Tel Aviv asks more often, but the failure rate is similar in every office (57–67%)."))
    s.add(kpis([("app access conversations", n), ("failures", f"{fail} · {fail / n:.0%}"),
                ("apps (intents)", a.user_intent.nunique()), ("routed to an approver", f"{a.approval.mean():.0%}"),
                ("pattern A · seat/license fail", f"{A['any'].mean():.0%}"), ("pattern A conversations", len(A))]))
    s.add(timeline_strip(A, "Seat / license"))
    s.add(grid(
        card("Sparse intents…", fig_html(_intent_bars(a), 430),
             "16 apps, mostly fewer than 10 conversations each. Only Figma is big enough to stand out on its own.",
             ic="chart-column"),
        card("…but one clear shared pattern", fig_html(_pattern_bars(a), 430),
             f"<b>Pattern A</b> (seat or license that needs approval): {A[T].mean():.0%} takeover. <b>Patterns B and C</b> (owner, admin or other approver) fail less and are kept "
             "as a note below. Pattern assigned from the agent's own wording.",
             ic="layers")))
    s.add(_evidence(a))
    s.add(flag(
        "<b>Root cause: the agent stops at “request sent”.</b> "
        f"<b>A</b>: after approval nothing provisions the seat, so IT does it by hand ({int(A.it_after_approval.sum())} IT "
        f"posts literally say “approval came through”), and in {int(A.auto_promise.sum())} chats the agent says "
        f"it will happen automatically (IT then assigned it in {int((A.auto_promise & A[T]).sum())}). This is an <b>integration gap</b>, plus a claim of automation to correct."))
    s.add(grid(card("Intervention: close the loop after approval", _plan(a), ic="target")))
    s.add(grid(card("Supporting note: patterns B and C", _note_bc(a),
                    "A transcript sample shows B and C are the same kind of request in different words.", ic="circle-slash")))
    s.add(grid(card("How robust is this?", _robust(a),
                    "Pattern A fails more than B in each office and in both enrichment versions, so it is not a one-off. "
                    "<b>Sensitive:</b> the pattern split is a keyword rule on the agent's wording; n per cell is small "
                    "(&lt; 20), so treat the per-cell rates as directional. 24 of the 31 chats are Figma. <b>Data note:</b> 25 of 1,000 transcripts "
                    "(2.5%, 5 here) have employee and agent roles swapped; they are kept as-is. <b>Would change the ranking:</b> evidence that seat assignment cannot be automated for these apps (no admin API or licence-pool budget), or that IT already batches the provisioning at negligible cost.", ic="scale")))
    return [s]
