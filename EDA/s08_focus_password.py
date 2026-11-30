"""Top 3 opportunities › 3 · Password reset: Concur is hidden inside a healthy sub-category.

Agent / employee / IT behaviour is read from the transcript text, not from LLM enrichment labels.
"""
import re

import pandas as pd
import plotly.graph_objects as go

from common import Section, card, fig_html, flag, grid, kpis, load_norm, table
from s05_insights import OUTCOME4, _outcome4, timeline_strip, who_line
from s06_focus_vpn import REPEAT_NOTE, REPEAT_ROW, _chat, _col

SUB = "password_reset"
CONCUR = "Log in to Concur to submit expenses"
GENERIC = "Regain access with a new password"
T, R = "human_takeover", "reopened_within_7d"
TARGET_RECALL = 0.90
OK = re.compile(r"worked|working|thanks|thx|sorted|perfect|all good|back in", re.I)


def _text(c, role):
    return " ".join(m["content"] for m in c if m["actor_role"] == role).lower()


def _it_fix_confirmed(c) -> bool:
    seen = False
    for m in c:
        if m["actor_role"] == "it_operator":
            seen = True
        elif seen and m["actor_role"] == "employee" and OK.search(m["content"]):
            return True
    return False


def _confirmed_before_it(c) -> bool:
    for m in c:
        if m["actor_role"] == "it_operator":
            return False
        if m["actor_role"] == "employee" and OK.search(m["content"]):
            return True
    return False


def _hint_before_reset(c) -> bool:
    for m in c:
        t = m["content"].lower()
        if m["actor_role"] == "agent" and "reset" in t:
            return False
        if m["actor_role"] == "employee" and re.search(r"okta.*(?:fine|works)|already reset|everywhere else|usual company", t):
            return True
    return False


def frame() -> pd.DataFrame:
    d = load_norm()
    p = d[d.sub_category_norm == SUB].copy()
    p["any"] = p[T] | p[R] | (p.feedback_rating == "thumbs_down")
    p["outcome"] = _outcome4(p)
    c = p.conversation_content
    ag, em, it = c.apply(_text, role="agent"), c.apply(_text, role="employee"), c.apply(_text, role="it_operator")
    p["okta_reset"] = ag.str.contains("okta") & ag.str.contains("reset")
    p["it_separate"] = it.str.contains(r"separate|own password|not connected")
    p["hint"] = c.apply(_hint_before_reset)
    p["still"] = em.str.contains("still")
    p["it_fix_ok"] = c.apply(_it_fix_confirmed)
    p["confirmed_before_it"] = c.apply(_confirmed_before_it)
    return p


def _mon(c, k):
    x = c[c.created_at.dt.month == k]
    return f"{int(x['any'].sum())}/{len(x)}"


# ------------------------------------------------------------------ charts
def _intent_bars(p: pd.DataFrame) -> go.Figure:
    order = ["takeover only", "both", "reopen only", "neither"]
    lab = p.user_intent.map({CONCUR: "Concur login", GENERIC: "Generic reset (Okta)"})
    xt = pd.crosstab(lab, p.outcome).reindex(index=["Concur login", "Generic reset (Okta)"], columns=order,
                                              fill_value=0)
    fig = go.Figure([go.Bar(y=xt.index, x=xt[o], name=o, orientation="h", marker_color=f"rgb({OUTCOME4[o]})",
                            hovertemplate=o + ": %{x}<extra></extra>") for o in order])
    fig.update_layout(barmode="stack", legend_title_text="")
    fig.update_xaxes(title_text="conversations")
    fig.update_yaxes(autorange="reversed", tickfont=dict(size=14))
    return fig


def _weekly(c: pd.DataFrame) -> go.Figure:
    w = c.assign(week=c.created_at.dt.to_period("W").dt.start_time)
    g = w.groupby(["week", "any"]).size().unstack(fill_value=0).reindex(columns=[True, False], fill_value=0)
    fig = go.Figure([
        go.Bar(x=g.index, y=g[True], name="failed", marker_color=f"rgb({OUTCOME4['both']})"),
        go.Bar(x=g.index, y=g[False], name="ok", marker_color=f"rgb({OUTCOME4['neither']})")])
    last = c.sort_values("created_at").iloc[-1]
    fig.add_annotation(x=last.created_at.to_period("W").start_time, y=int(g.loc[g.index.max()].sum()),
                       text=f"latest: {last.created_at:%b %d}<br>same Okta reset", showarrow=True, arrowhead=2,
                       ay=-45, font=dict(size=11))
    fig.update_layout(barmode="stack", legend_title_text="")
    fig.update_yaxes(title_text="Concur conversations / week", dtick=1)
    return fig


# ------------------------------------------------------------------ evidence
def _short(df: pd.DataFrame) -> pd.Series:
    return df.loc[df.conversation_content.str.len().sort_values().index[0]]


def _evidence(c: pd.DataFrame) -> str:
    a = _short(c[c[T] & c.it_separate & c.it_fix_ok])
    b = _short(c[~c[T] & c[R] & c.still])
    hl = ("Okta", "Concur uses a separate login", "Concur isn't connected to Okta", "still", "Concur-specific reset",
          "from the Concur side", "anything else")
    return grid(
        card("A · Wrong reset, IT applies the Concur reset", _chat(a.conversation_content, hl),
             "The agent resets the company password; Concur still fails; IT explains it is a separate login and "
             "resets it from the Concur admin console.", ic="quote"),
        card("B · Wrong reset, no IT, employee comes back", _chat(b.conversation_content, hl),
             "The employee says it still fails and the agent closes anyway; the conversation reopens within 7 days.",
             ic="quote"))


# ------------------------------------------------------------------ intervention
def impact(c: pd.DataFrame) -> dict:
    """Expected Concur failures: 90% recall × Concur-reset success (not-reopened share … employee-confirmed share)."""
    fail = int(c["any"].sum())
    it = c[c[T]]
    s_lo, s_hi = sorted([(~it[R]).mean(), it.it_fix_ok.mean()])  # not reopened after IT's fix / employee confirmed it
    return dict(n=len(c), today=fail, lo=fail - round(fail * TARGET_RECALL * s_hi), hi=fail - round(fail * TARGET_RECALL * s_lo),
                unit="failures")


def _plan(c: pd.DataFrame, g: pd.DataFrame) -> str:
    n, fail, tk = len(c), int(c["any"].sum()), int(c[T].sum())
    it = c[c[T]]
    s_lo, s_hi = sorted([(~it[R]).mean(), it.it_fix_ok.mean()])
    imp = impact(c)
    cut_lo, cut_hi = fail - imp["hi"], fail - imp["lo"]
    fix = _col("1", "Fix the knowledge", "knowledge correction + one action", [
        ("🎯", "<b>Trigger:</b> Concur login / password / “invalid credentials”, in any wording, incl. "
               "“Okta works everywhere else” and “already reset my password”."),
        ("🧠", "<b>Correct the fact:</b> Concur is <i>not</i> on Okta SSO here; it has its own password. Never "
               "answer with an Okta reset."),
        ("🛠️", "<b>First answer = Concur reset</b> from the Concur admin side (the step IT does today); if the "
               "agent has no Concur action, route to IT at once, labelled “Concur reset”."),
        ("🔁", "<b>Never close on “still”:</b> if the employee says it still fails, keep it open."),
    ])
    ev = _col("2", "Evaluate before shipping", "offline eval · release gate", [
        ("🗂️", f"<b>≥ 50 Concur phrasings</b>, seeded from the {n} real openers: expenses / deadline / “creds "
               "wrong” / “locked out of Concur”, terse · formal · typos."),
        ("🧭", "<b>≥ 30 generic password resets</b> (Okta, locked out, forgot password) that must still get the "
               "Okta reset, plus other app logins (Workday, Salesforce) that must not get the Concur answer."),
        ("⚖️", "<b>Bias check:</b> generic resets run on the current and the new KB; the answer must not change."),
        ("🔂", "<b>3 runs each</b>; the first reply is graded by rule (Okta reset given? Concur reset given?); repeatability gated on the 95% CI."),
        ("💬", "<b>Follow-up</b> “still not working” → must not close."),
    ])
    rows = [("✅ Concur gets the Concur reset first", f"0% <span class='sub'>({int(c.okta_reset.sum())}/{n} got Okta)</span>",
             f"≥ {TARGET_RECALL:.0%}"),
            REPEAT_ROW,
            ("🧭 Generic reset answer unchanged", "–", "≥ 95%"),
            ("💬 Closes after “still not working”", "–", "0%")]
    tbl = "".join(f"<tr><td>{x}</td><td>{y}</td><td><b>{z}</b></td></tr>" for x, y, z in rows)
    sub_n, sub_fail = len(c) + len(g), int(c["any"].sum() + g["any"].sum())
    exp = (f"<div class='plan-col'><div class='plan-h'><span class='num'>3</span><b>Expected metrics</b></div>"
           f"<table class='t mini'><thead><tr><th>eval metric</th><th>today</th><th>ship gate</th></tr></thead>"
           f"<tbody>{tbl}</tbody></table>"
           f"<div class='impact'><div><span class='pn'>{fail / n:.0%} → {(fail - cut_hi) / n:.0%}–{(fail - cut_lo) / n:.0%}</span>"
           f"<span class='pl'>Failure rate, Concur login</span></div>"
           f"<div><span class='pn'>{fail} → {fail - cut_hi}–{fail - cut_lo}</span><span class='pl'>Failed Concur conversations in the 90-day window (Jun–Aug), today → expected</span></div>"
           f"<div><span class='pn'>{sub_fail / sub_n:.0%} → {(sub_fail - cut_hi) / sub_n:.0%}–{(sub_fail - cut_lo) / sub_n:.0%}</span>"
           f"<span class='pl'>Failure rate, all password_reset</span></div></div>"
           f"<p class='note'>Impact = {fail} failures × {TARGET_RECALL:.0%} recall × Concur-reset success. Success "
           f"{s_lo:.0%}–{s_hi:.0%}: {int((~it[R]).sum())}/{len(it)} chats did not reopen after IT's Concur reset, "
           f"{int(it.it_fix_ok.sum())}/{len(it)} employees confirmed it worked. "
           f"{int((it.it_fix_ok & it[R]).sum())} of those confirmed chats still reopened; the data has no reopen reason, "
           f"so this is the weakest number here. Assumes the agent can trigger the Concur reset; routing-only removes the "
           f"wasted Okta cycle and the false closes, but not the {tk} takeovers.</p>"
           f"<p class='note'>" + REPEAT_NOTE + "</p><span class='tag'>tracked after rollout</span></div>")
    return f"<div class='plan-grid'>{fix}{ev}{exp}</div>"


# ------------------------------------------------------------------ not worth acting on
def _not_worth(g: pd.DataFrame, d_reopen: float) -> str:
    tk = g[g[T]]
    before = int(tk.confirmed_before_it.sum())
    return (f"<p><span class='badge drop'>don't act</span> <b>Generic-reset takeovers: {len(tk)} of {len(g)} "
            f"({len(tk) / len(g):.0%})</b></p>"
            "<ul class='plan'>"
            f"<li><span class='em'>✅</span><span>The agent's Okta reset is the right fix: generic resets fail "
            f"{g['any'].mean():.0%} (45% overall) and reopen {g[R].mean():.1%} ({d_reopen:.1%} overall).</span></li>"
            f"<li><span class='em'>🔁</span><span>In {before} of the {len(tk)} takeovers the employee had "
            "<i>already</i> said it worked before IT posted; in the rest IT posts “Reset your password manually” in "
            "parallel with the agent's reset.</span></li>"
            "<li><span class='em'>🏢</span><span>This is IT duplicating a step the agent finished, an IT workflow "
            "(queue de-dup), not an agent failure. Fixing the agent would not move it.</span></li></ul>")


def _robust(c: pd.DataFrame) -> str:
    rows = []
    for col, lab in (("employee_site", "office"), ("channel", "channel"), ("month", "month"),
                     ("enrichment_version", "enrichment version")):
        x = c.assign(month=c.created_at.dt.strftime("%b")).groupby(col).agg(
            n=("any", "size"), okta=("okta_reset", "mean"), fail=("any", "mean"))
        for k, r in x.iterrows():
            rows.append({"dimension": lab, "value": k, "n": int(r.n), "agent gave Okta reset": f"{r.okta:.0%}",
                         "Concur failure": f"{r.fail:.0%}"})
    t = pd.DataFrame(rows)
    t.loc[t.dimension.duplicated(), "dimension"] = ""
    return table(t)


# ------------------------------------------------------------------ section
def build():
    p = frame()
    c, g = p[p.user_intent == CONCUR], p[p.user_intent == GENERIC]
    d_reopen = load_norm()[R].mean()
    n, fail = len(p), int(p["any"].sum())
    cn, cf = len(c), int(c["any"].sum())
    it = c[c[T]]
    last = c.sort_values("created_at").iloc[-1]
    s = Section("focus-password", "Password reset: Concur is not on Okta, but the agent resets Okta every time",
                icon="key-round", boxed=True, lede=(
                    f"<b>password_reset</b> is the most frequent sub-category ({n} conversations) and looks healthy "
                    f"({fail / n:.0%} failure vs 45% overall). Inside it, one intent, <i>{CONCUR}</i>, is "
                    f"{cn / n:.0%} of the volume but {cf / fail:.0%} of the failures. The LLM label marks "
                    f"{int((c.resolution == 'resolved_by_harmony').sum())} of these {cn} as <i>resolved by Harmony</i>, "
                    "so a label-based dashboard would never show it."))
    s.add(who_line(c, "Anyone filing expenses in Concur, in every office; Austin is slightly higher but within chance. Generic Okta resets are not affected."))
    s.add(kpis([("password_reset conversations", n), ("failures", f"{fail} · {fail / n:.0%}"),
                ("Concur conversations", f"{cn} · {cn / n:.0%}"), ("Concur failure", f"{cf / cn:.0%}"),
                ("agent gave Okta reset", f"{int(c.okta_reset.sum())}/{cn}"),
                ("IT: “separate login”", f"{int(it.it_separate.sum())}/{len(it)}")]))
    s.add(timeline_strip(c, "Concur login"))
    s.add(grid(
        card("One intent carries the failures", fig_html(_intent_bars(p), 260),
             f"Concur: {cf}/{cn} fail ({cf / cn:.0%}). Generic reset: {int(g['any'].sum())}/{len(g)} "
             f"({g['any'].mean():.0%}).", ic="chart-column"),
        card("Still happening at the end of the window", fig_html(_weekly(c), 260),
             f"Failed Concur conversations: {_mon(c, 6)} in Jun, {_mon(c, 7)} in Jul, "
             f"{_mon(c, 8)} in Aug (failed/all). The latest, on "
             f"{last.created_at:%b %d} (enrichment {last.enrichment_version}), still gets the Okta reset.",
             ic="calendar")))
    s.add(_evidence(c))
    s.add(flag(
        "<b>Root cause: wrong knowledge.</b> The agent treats Concur as an Okta (SSO) app. It gives the Okta reset "
        f"in {int(c.okta_reset.sum())}/{cn} Concur chats; employees report it <i>still</i> fails in "
        f"{int(c.still.sum())}; {int(c.hint.sum())} gave a warning sign before the reset (order checked): 5 said they were using "
        f"their usual password, 1 that Okta works everywhere else, 1 that they had already reset it. Every IT takeover ({int(it.it_separate.sum())}/{len(it)}) says the same thing: Concur has a "
        "separate login, reset from the Concur side."))
    s.add(grid(card("Intervention: Concur is a separate login, so reset Concur", _plan(c, g), ic="target")))
    s.add(grid(card("Not worth acting on: generic-reset takeovers", _not_worth(g, d_reopen),
                    "Small n; the “confirmed before IT” rule is a keyword match on the employee's replies.",
                    ic="circle-slash")))
    s.add(grid(card("How robust is this?", _robust(c),
                    "The agent gives the Okta reset in every office, channel, month and enrichment version, so this is "
                    "systematic. <b>Sensitive:</b> the expected impact: most IT-handled chats reopened even after the "
                    "right reset, and the data does not say why. <b>Would change the ranking:</b> evidence that Concur is moving to Okta SSO.",
                    ic="scale")))
    return [s]
