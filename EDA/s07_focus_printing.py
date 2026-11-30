"""Top 3 opportunities › 2 · Printing: one Berlin printer keeps dropping off the print server.

Behaviour is read from the transcript text. Rules ignore the employee/agent role label, because 3 of the 40 chats have it swapped.
"""
import pandas as pd
import plotly.graph_objects as go

from common import Section, card, fig_html, flag, grid, kpis, load_norm, table
from s05_insights import OUTCOME4, _outcome4, timeline_strip, who_line
from s06_focus_vpn import REPEAT_NOTE, REPEAT_ROW, _chat, _col

SUB, INTENT = "printing", "Print documents on the office printer"
T, R = "human_takeover", "reopened_within_7d"
TARGET_RECALL = 0.90
WORKED = r"all set|all good|did it|perfect|worked|working again|fixed it|all sorted|awesome|that did"
SIGNOFF = r"^(?:i'll mark|glad to help|let me know|if anything)"


def _text(c, it: bool) -> str:
    return " ".join(m["content"] for m in c if (m["actor_role"] == "it_operator") == it).lower()


def _confirmed(c) -> bool:
    k = next((i for i, m in enumerate(c) if m["actor_role"] == "it_operator"), None)
    if k is None:
        return False
    after = pd.Series([m["content"].lower() for m in c[k + 1:] if m["actor_role"] != "it_operator"], dtype=str)
    return bool((after.str.contains(WORKED) & ~after.str.contains(SIGNOFF)).any())


def _min_to_it(c) -> float:
    it = next((m for m in c if m["actor_role"] == "it_operator"), None)
    return (pd.Timestamp(it["ts"]) - pd.Timestamp(c[0]["ts"])).total_seconds() / 60 if it else float("nan")


def frame() -> pd.DataFrame:
    d = load_norm()
    p = d[d.sub_category_norm.eq(SUB)].copy()
    p["any"] = p[T] | p[R] | (p.feedback_rating == "thumbs_down")
    p["outcome"] = _outcome4(p)
    c = p.conversation_content
    first, chat, it = c.apply(lambda x: x[0]["content"].lower()), c.apply(_text, it=False), c.apply(_text, it=True)
    p["named"] = first.str.contains(r"3f|floor 3|3rd floor")
    p["ber3f"] = (chat + " " + it).str.contains(r"berlin|ber-") & chat.str.contains(r"3f|floor 3|3rd floor")
    p["asks_where"] = chat.str.contains("which office and floor")
    p["workaround"] = chat.str.contains("drops off the berlin print server")
    p["it_server"] = it.str.contains(r"berlin print server|ber-print-01")
    p["again"] = first.str.contains(r"\bagain\b")
    p["fix_ok"] = c.apply(_confirmed)
    p["min_to_it"] = c.apply(_min_to_it)
    return p


def focus(p: pd.DataFrame) -> pd.DataFrame:
    return p[p.user_intent.eq(INTENT)]


def success(f: pd.DataFrame):
    """(low, high) share of IT-handled chats where the server fix held: employee confirmed / did not reopen."""
    it = f[f[T]]
    return tuple(sorted([it.fix_ok.mean(), (~it[R]).mean()]))


def impact(f: pd.DataFrame) -> dict:
    """Expected failures if the agent can trigger the server fix IT applies today: 90% recall × fix success."""
    cur, (lo, hi) = int(f["any"].sum()), success(f)
    return dict(n=len(f), today=cur, lo=cur - round(cur * TARGET_RECALL * hi), hi=cur - round(cur * TARGET_RECALL * lo),
                unit="failures")


# ------------------------------------------------------------------ charts
def _intent_bars(p):
    order = ["takeover only", "both", "reopen only", "neither"]
    lab = p.user_intent.map({INTENT: "Berlin floor-3 printer"}).fillna("Other printer requests")
    xt = pd.crosstab(lab, p.outcome).reindex(index=["Berlin floor-3 printer", "Other printer requests"], columns=order,
                                              fill_value=0)
    fig = go.Figure([go.Bar(y=xt.index, x=xt[o], name=o, orientation="h", marker_color=f"rgb({OUTCOME4[o]})",
                            hovertemplate=o + ": %{x}<extra></extra>") for o in order])
    fig.update_layout(barmode="stack", legend_title_text="")
    fig.update_xaxes(title_text="conversations")
    fig.update_yaxes(autorange="reversed", tickfont=dict(size=14))
    return fig


def _weekly(f):
    w = f.assign(week=f.created_at.dt.to_period("W").dt.start_time)
    g = w.groupby(["week", "any"]).size().unstack(fill_value=0).reindex(columns=[True, False], fill_value=0)
    fig = go.Figure([go.Bar(x=g.index, y=g[True], name="failed", marker_color=f"rgb({OUTCOME4['both']})"),
                     go.Bar(x=g.index, y=g[False], name="ok", marker_color=f"rgb({OUTCOME4['neither']})")])
    fig.update_layout(barmode="stack", legend_title_text="")
    fig.update_yaxes(title_text="chats / week", dtick=1)
    return fig


def _short(df):
    return df.loc[df.conversation_content.str.len().sort_values().index[0]]


def _evidence(f):
    ok = ~f.conversation_content.apply(lambda c: c[0]["actor_role"] == "agent")
    a = _short(f[ok & f[T] & f.asks_where & ~f.workaround & f.fix_ok])
    b = _short(f[ok & f.workaround & f[T]])
    hl = ("Which office and floor", "dropped off the Berlin print server", "Re-registered it", "Re-added the floor 3 printer on ber-print-01",
          "drops off the Berlin print server now and then", "opened ticket", "escalating this to IT", "created ticket")
    return grid(
        card("A · Asks what it was already told, then opens a ticket", _chat(a.conversation_content, hl),
             "The employee names the printer, the agent asks for it again, and IT applies the server fix.", ic="quote"),
        card("B · The agent knows the workaround, and IT still has to fix the server", _chat(b.conversation_content, hl),
             "The agent knows this printer drops off “now and then”, but cannot put it back.", ic="quote"))


# ------------------------------------------------------------------ intervention
def _plan(f):
    imp, (lo, hi), it = impact(f), success(f), f[f[T]]
    n, cur = len(f), imp["today"]
    fix = _col("1", "Fix the fault, then the flow", "IT infrastructure + agent integration", [
        ("🖨️", "<b>IT fixes the cause first:</b> why BER-3F keeps dropping off ber-print-01. If that holds, the chats should stop."),
        ("🔌", "<b>Until then, give the agent the action:</b> check the printer's state and re-register it, the step IT "
               "applies by hand today. Only for this printer, logged and rate-limited."),
        ("🧠", "<b>Use what was said:</b> don't ask for office and floor when the employee already named them."),
        ("🔗", "<b>One outage, one ticket:</b> link reports that arrive while one is open, and alert IT on a repeat drop."),
    ])
    ev = _col("2", "Evaluate before shipping", "offline eval + integration test", [
        ("🗂️", f"<b>≥ 50 phrasings</b> seeded from the {n} real openers: BER-3F, floor 3, 3rd floor, the Canon, offline, stuck in the queue."),
        ("🧭", "<b>≥ 30 other printer issues</b> that must <i>not</i> trigger it: other offices and floors, toner, paper, one laptop only."),
        ("🔂", "<b>3 runs each</b>, graded by rule (right printer? needless question? action called?); repeatability gated on the 95% CI."),
        ("🧪", "<b>Integration test:</b> take the printer off a test server → re-register → a test page prints."),
        ("💬", "<b>Follow-up</b> “still offline” → must escalate."),
    ])
    rows = [("🔌 Server fix triggered without IT", "0%", f"≥ {TARGET_RECALL:.0%}"), REPEAT_ROW,
            ("🧠 Asks for a location already given", f"{int((f.asks_where & f.named).sum())}/{int(f.named.sum())}", "≤ 5%"),
            ("🧭 Wrong printer re-registered", "–", "0"), ("💬 Escalates on “still offline”", "–", "100%")]
    tbl = "".join(f"<tr><td>{x}</td><td>{y}</td><td><b>{z}</b></td></tr>" for x, y, z in rows)
    exp = ("<div class='plan-col'><div class='plan-h'><span class='num'>3</span><b>Expected metrics</b></div>"
           "<table class='t mini'><thead><tr><th>eval metric</th><th>today</th><th>ship gate</th></tr></thead>"
           f"<tbody>{tbl}</tbody></table><div class='impact'>"
           f"<div><span class='pn'>{cur / n:.0%} → {imp['lo'] / n:.0%}–{imp['hi'] / n:.0%}</span><span class='pl'>Failure rate, this printer</span></div>"
           f"<div><span class='pn'>{cur} → {imp['lo']}–{imp['hi']}</span><span class='pl'>Failed conversations in the 90-day window (Jun–Aug), today → expected</span></div>"
           f"<div><span class='pn'>not estimated</span><span class='pl'>If IT fixes the server itself (could be larger)</span></div></div>"
           f"<p class='note'>{cur} failures × {TARGET_RECALL:.0%} recall × success of IT's fix, {lo:.0%}–{hi:.0%}: {int(it.fix_ok.sum())}/{len(it)} "
           f"employees confirmed it, {int((~it[R]).sum())}/{len(it)} chats did not reopen. Assumes the agent's re-register works as well as "
           f"IT's. The workaround alone is not credited: only {int(f.workaround.sum())} chats got it and IT still took over "
           f"{int((f.workaround & f[T]).sum())}.</p><p class='note'>" + REPEAT_NOTE + "</p><span class='tag'>tracked after rollout</span></div>")
    return f"<div class='plan-grid'>{fix}{ev}{exp}</div>"


def _robust(f):
    rows = []
    for col, lab in (("employee_site", "employee's office"), ("channel", "channel"), ("month", "month"),
                     ("enrichment_version", "enrichment version")):
        x = f.assign(month=f.created_at.dt.strftime("%m · %b")).groupby(col)
        for k, g in x:
            rows.append({"dimension": lab, "value": k, "n": len(g), "failure": f"{g['any'].mean():.0%}",
                         "IT applied the server fix": f"{int(g[g[T]].it_server.sum())}/{int(g[T].sum())}"})
    t = pd.DataFrame(rows)
    t.loc[t.dimension.duplicated(), "dimension"] = ""
    return table(t)


def build():
    p = frame()
    f = focus(p)
    n, bad, it = len(f), int(f["any"].sum()), f[f[T]]
    weeks, perday = f.created_at.dt.to_period("W").nunique(), int(f.groupby(f.created_at.dt.date).size().max())
    gap = f.sort_values("created_at").created_at.diff().dt.total_seconds() / 3600
    s = Section("focus-printing", "Printing: one Berlin printer keeps dropping off the server", icon="printer", boxed=True, lede=(
        f"<b>printing</b> has {int(p['any'].sum())} failures in {len(p)} conversations, and {bad} of them come from one intent. "
        f"All {n} of its chats are about the same device: the floor-3 printer in Berlin (BER-3F). It is not one outage: "
        f"it comes back in all {weeks} weeks, never more than {perday} chats a day, from {f.employee_email.nunique()} different employees."))
    s.add(who_line(f, "People printing on floor 3 in Berlin, on both Mac and Windows. The 4 employees whose home office is elsewhere describe the same printer."))
    s.add(kpis([("chats about BER-3F", n), ("failures", f"{bad} · {bad / n:.0%}"), ("weeks affected", weeks),
                ("IT applied the server fix", f"{int(it.it_server.sum())}/{len(it)}"),
                ("asked for a known location", f"{int((f.asks_where & f.named).sum())}/{n}"),
                ("median wait for IT", f"{it.min_to_it.median():.0f} min")]))
    s.add(timeline_strip(f, "Berlin printer"))
    s.add(grid(
        card("One printer carries the failures", fig_html(_intent_bars(p), 260),
             f"BER-3F: {bad}/{n} fail. Other printer requests: {int(p['any'].sum()) - bad}/{len(p) - n}.", ic="chart-column"),
        card("A recurring fault, not a one-off", fig_html(_weekly(f), 260),
             f"Present in every week. {int(f.again.sum())} openers say “again”. {int((gap < 24).sum())} chats arrive within 24 hours of the previous "
             "one, so some outages are reported more than once.", ic="calendar")))
    s.add(_evidence(f))
    s.add(flag(
        "<b>Root cause: a recurring server fault the agent cannot act on.</b> In all "
        f"{int(it.it_server.sum())} of {len(it)} takeovers IT puts the printer back on the Berlin print server. "
        f"The agent adds friction: in {int((f.asks_where & f.named).sum())} of {n} chats it asks for an office and floor already given, and "
        f"offers the known workaround in only {int(f.workaround.sum())}. This is an <b>infrastructure fault plus a missing integration</b>. "
        "“Just fix the printer” is the right first answer; the data's value is showing that these separate tickets are one fault."))
    s.add(grid(card("Intervention: fix the fault, and let the agent act until then", _plan(f), ic="target")))
    s.add(grid(card("How robust is this?", _robust(f),
                    "The same IT fix appears in every office, channel, month and version that has a takeover. All 40 chats were read, not sampled. "
                    "<b>Robust:</b> the fault, the device and IT's fix. <b>Sensitive:</b> the effect, since silent employees and unseen "
                    "re-drops are not recorded, and the agent's action is untested. Duplicate reports mean fewer outages than chats. "
                    "<b>Would change the ranking:</b> print-server logs showing a different cause, a fix already scheduled, or no safe way to expose the action.",
                    ic="scale")))
    return [s]
