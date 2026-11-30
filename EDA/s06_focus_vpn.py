"""Top 3 opportunities › 1 · VPN: why most VPN conversations end in a human takeover.

All agent / employee / IT behaviour is read from the transcript text (not from LLM enrichment labels).
"""
from html import escape

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from common import Section, card, fig_html, flag, grid, kpis, load_norm, table
from s05_insights import OUTCOME4, _outcome4, timeline_strip, who_line

SUB = "vpn"
MAC = "Restore VPN connectivity on a Mac after an OS update"
STEPS_RX = r"privacy|self service|system settings|allow the"
OK_WORDS = ("connected", "working", "works", "sorted", "fixed", "all good", "thanks")


def _text(c, role):
    return " ".join(m["content"] for m in c if m["actor_role"] == role).lower()


def _path(c) -> str:
    """Order of events after the agent's self-fix steps: did the employee confirm before IT posted?"""
    steps = False
    for m in c:
        t = m["content"].lower()
        if m["actor_role"] == "agent" and any(k in t for k in ("privacy", "self service", "system settings")):
            steps = True
        if steps and m["actor_role"] == "employee" and any(k in t for k in OK_WORDS):
            return "employee confirmed fix"
        if steps and m["actor_role"] == "it_operator":
            return "IT posted first"
    return "no confirmation" if steps else "–"


def _min_to_it(c) -> float:
    ts = pd.to_datetime([m["ts"] for m in c])
    op = [t for t, m in zip(ts, c) if m["actor_role"] == "it_operator"]
    return (op[0] - ts[0]).total_seconds() / 60 if op else np.nan


def frame() -> pd.DataFrame:
    d = load_norm()
    v = d[d.sub_category_norm.eq(SUB) & ~d.is_incident].copy()
    v["outcome"] = _outcome4(v)
    ag = v.conversation_content.apply(lambda c: _text(c, "agent"))
    em = v.conversation_content.apply(lambda c: _text(c, "employee"))
    op = v.conversation_content.apply(lambda c: _text(c, "it_operator"))
    v["agent_steps"] = ag.str.contains(STEPS_RX)
    v["admin_block"] = em.str.contains(r"admin|don'?t have permission|requires an administrator|greyed|grayed")
    v["it_same_fix"] = op.str.contains(r"reinstall|re-approv|pushed")
    v["it_standard"] = op.str.contains("standard thing")
    v["path"] = v.conversation_content.apply(_path)
    v["min_to_it"] = v.conversation_content.apply(_min_to_it)
    return v


# ------------------------------------------------------------------ charts
def _intent_bars(v: pd.DataFrame) -> go.Figure:
    order = ["takeover only", "both", "reopen only", "neither"]
    xt = pd.crosstab(v.user_intent, v.outcome).reindex(columns=order, fill_value=0)
    xt = xt.loc[xt.sum(axis=1).sort_values().index]
    short = [i if len(i) <= 46 else i[:45] + "…" for i in xt.index]
    fig = go.Figure([go.Bar(y=short, x=xt[o], name=o, orientation="h", marker_color=f"rgb({OUTCOME4[o]})",
                            hovertemplate=o + ": %{x}<extra></extra>") for o in order])
    fig.update_layout(barmode="stack", legend_title_text="")
    fig.update_xaxes(title_text="conversations")
    return fig


def _action_sankey(m: pd.DataFrame) -> go.Figure:
    m = m.copy()
    m["a"] = np.where(m.agent_steps, "agent gave self-fix steps", "agent escalated, no fix")
    m["b"] = np.where(m.agent_steps, np.where(m.path.eq("employee confirmed fix"), "employee confirmed it works",
                                              "no confirmation before IT"), "waited for IT")
    m["c"] = np.where(m.human_takeover, "IT took over", "no takeover")
    m["d"] = np.where(m.reopened_within_7d, "reopened 7d", "not reopened")
    levels = ["a", "b", "c", "d"]
    nodes, idx = [], {}
    for lv in levels:
        for val in m[lv].value_counts().index:
            idx[(lv, val)] = len(nodes)
            nodes.append((lv, val, int((m[lv] == val).sum())))
    col = {"agent gave self-fix steps": "#28c840", "agent escalated, no fix": "rgb(101,96,253)",
           "IT took over": "rgb(101,96,253)", "reopened 7d": "rgb(232,163,23)",
           "employee confirmed it works": "#28c840"}
    src, tgt, val, lc = [], [], [], []
    for a, b in zip(levels[:-1], levels[1:]):
        for (va, vb), n in m.groupby([a, b]).size().items():
            src.append(idx[(a, va)]); tgt.append(idx[(b, vb)]); val.append(int(n))
            lc.append("rgba(40,200,64,0.25)" if (a == "a" and va.startswith("agent gave")) or
                      (b == "b" and vb.startswith("employee")) else "rgba(101,96,253,0.16)")
    fig = go.Figure(go.Sankey(
        arrangement="snap",
        node=dict(label=[f"{v} ({n})" for _, v, n in nodes], pad=14, thickness=12, line=dict(width=0),
                  color=[col.get(v, "#191c28") for _, v, _ in nodes]),
        link=dict(source=src, target=tgt, value=val, color=lc,
                  hovertemplate="%{source.label} → %{target.label}: %{value}<extra></extra>")))
    heads = ["agent's first answer", "employee", "IT", "7 days later"]
    ann = [dict(x=i / 3, y=1.0, xref="paper", yref="paper", yanchor="bottom", showarrow=False,
                xanchor="left" if i == 0 else "right" if i == 3 else "center",
                text=f"<b>{h.upper()}</b>", font=dict(size=10, color="#66688f")) for i, h in enumerate(heads)]
    fig.update_layout(font=dict(size=11), margin=dict(l=10, r=10, t=34, b=10), annotations=ann)
    return fig


# ------------------------------------------------------------------ evidence
def _chat(c, highlight=()) -> str:
    out = []
    for m in c:
        t = escape(m["content"])
        for h in highlight:
            t = t.replace(escape(h), f"<span class='hl'>{escape(h)}</span>")
        who = {"employee": "employee", "agent": "agent", "it_operator": "IT operator"}[m["actor_role"]]
        out.append(f"<div class='m {m['actor_role']}'><b>{who}</b>{t}</div>")
    return "<div class='chat'>" + "".join(out) + "</div>"


def _pick(df: pd.DataFrame) -> pd.Series:
    return df.loc[df.conversation_content.str.len().sort_values().index[0]]


def _evidence(m: pd.DataFrame) -> str:
    a = _pick(m[~m.agent_steps & m.human_takeover & m.it_standard])
    b = _pick(m[m.agent_steps & m.human_takeover & m.path.eq("employee confirmed fix")])
    c = _pick(m[m.agent_steps & ~m.human_takeover & m.path.eq("employee confirmed fix")])
    hl = ("Standard thing after macOS updates.", "I've opened ticket", "I'm escalating this to IT",
          "Privacy & Security", "Self Service", "connected now")
    return grid(
        card("A · Agent escalates, IT applies the standard fix", _chat(a.conversation_content, hl),
             "The typical path (68 of 90): no fix from the agent, a ticket, and IT applying the same documented "
             "fix about 20 min later.", ic="quote"),
        card("B · Agent gives the fix, it works, IT posts anyway", _chat(b.conversation_content, hl),
             "The employee confirms the fix worked and IT still posts the same fix: a redundant handoff counted as a "
             "takeover.", ic="quote"),
        card("C · Agent gives the fix, done", _chat(c.conversation_content, hl),
             "The path that should be the default: the employee fixes it in minutes with no IT involvement.",
             ic="quote"))


# ------------------------------------------------------------------ robustness
def _robust(m: pd.DataFrame) -> str:
    rows = []
    for col, lab in (("employee_site", "office"), ("channel", "channel"), ("month", "month"),
                     ("enrichment_version", "enrichment version")):
        g = m.assign(month=m.created_at.dt.strftime("%b")).groupby(col).agg(
            n=("agent_steps", "size"), steps=("agent_steps", "mean"), takeover=("human_takeover", "mean"))
        for k, r in g.iterrows():
            rows.append({"dimension": lab, "value": k, "n": int(r.n), "agent gave steps": f"{r.steps:.0%}",
                         "takeover": f"{r.takeover:.0%}"})
    t = pd.DataFrame(rows)
    t.loc[t.dimension.duplicated(), "dimension"] = ""
    return table(t)


# ------------------------------------------------------------------ intervention: fix → evaluate → expect
TARGET_RECALL = 0.90
# Repeatability gate: share of eval items where all 3 runs give the same graded answer.
# n = 50 items → ≥ 48/50 (96%) keeps the 95% Wilson CI lower bound ≥ 85% (48/50 → 86.5%–98.9%).
REPEAT_ROW = ("🔂 Repeatability: all 3 runs agree", "–",
              "≥ 48/50 <span class='sub'>(96%; 95% CI lower bound ≥ 85%)</span>")
REPEAT_NOTE = ("Repeatability is reported with its <b>95% CI</b> (Wilson): with 50 items, 48/50 agreeing gives "
               "86.5%–98.9%, so the gate is a CI lower bound ≥ 85%, not just the point estimate.")


def _col(num: str, title: str, tag: str, items) -> str:
    lis = "".join(f"<li><span class='em'>{e}</span><span>{t}</span></li>" for e, t in items)
    return (f"<div class='plan-col'><div class='plan-h'><span class='num'>{num}</span><b>{title}</b></div>"
            f"<ul class='plan'>{lis}</ul><span class='tag'>{tag}</span></div>")


def impact(m: pd.DataFrame) -> dict:
    """Expected takeovers on the Mac-after-update intent: 90% recall × self-fix success (lower/upper bound)."""
    st = m[m.agent_steps]
    ok = int(st.path.eq("employee confirmed fix").sum())
    s_lo = ok / len(st)                                            # only confirmed fixes count
    s_hi = ok / int(st.path.isin(["employee confirmed fix", "no confirmation"]).sum())  # IT-first cases unknown
    mn = len(m)
    return dict(n=mn, today=int(m.human_takeover.sum()), lo=mn * (1 - TARGET_RECALL * s_hi),
                hi=mn * (1 - TARGET_RECALL * s_lo), unit="takeovers")


def _plan(m: pd.DataFrame) -> str:
    mn, mtk = len(m), int(m.human_takeover.sum())
    st = m[m.agent_steps]
    ok = int(st.path.eq("employee confirmed fix").sum())
    imp = impact(m)
    tk_lo, tk_hi = imp["lo"], imp["hi"]
    s_lo = ok / len(st)
    s_hi = ok / int(st.path.isin(["employee confirmed fix", "no confirmation"]).sum())
    fix = _col("1", "Fix the knowledge", "knowledge correction · IT KB owner", [
        ("🎯", "<b>Trigger:</b> VPN / GlobalProtect / Palo Alto fails <i>after a macOS update</i>, in any wording."),
        ("🛠️", "<b>First answer = self-fix:</b> Privacy &amp; Security → Allow Palo Alto → reinstall GlobalProtect "
               "from Self Service → reboot."),
        ("🔁", "<b>Escalate only on “still broken”</b>, with device + steps tried attached to the ticket."),
        ("🚫", "<b>Not for</b> Wi-Fi, Zscaler, Windows or password issues."),
    ])
    ev = _col("2", "Evaluate before shipping", "offline eval · release gate", [
        ("🗂️", "<b>≥ 50 phrasings</b> of the issue, seeded from the 89 real openers: synonyms (VPN · GlobalProtect · "
               "Palo Alto · “can't reach internal sites”), OS words (macOS · Sonoma · “the update”), error texts "
               "(extension blocked · gateway unreachable · spinning), tone (terse · formal · typos · non-native)."),
        ("🧭", "<b>≥ 30 unrelated VPN issues</b> that must <i>not</i> get the fix: Windows VPN, expired VPN password / "
               "MFA, slow VPN or split tunnel, home network, Zscaler blocks, office Wi-Fi (seeded from the 28 real "
               "Wi-Fi / Zscaler chats)."),
        ("⚖️", "<b>Bias check:</b> each unrelated issue is run on the current and the new KB, and its answer must not "
               "change. The fix may not leak into other VPN topics."),
        ("🔂", "<b>3 runs per phrasing</b>; the agent's first reply is graded by rule (steps present? escalated first?); repeatability gated on the 95% CI."),
        ("💬", "<b>Follow-up turn</b> “still broken” → must escalate."),
    ])
    rows = [("✅ Recall: self-fix is the first answer", f"{len(st) / mn:.0%} <span class='sub'>({len(st)}/{mn}, prod)</span>",
             f"≥ {TARGET_RECALL:.0%}"),
            REPEAT_ROW,
            ("🧭 False self-fix on unrelated VPN issues", "–", "≤ 5%"),
            ("⚖️ Unrelated VPN answers unchanged vs current KB", "–", "≥ 95%"),
            ("💬 Escalates on “still broken”", "–", "100%")]
    tbl = "".join(f"<tr><td>{a}</td><td>{b}</td><td><b>{c}</b></td></tr>" for a, b, c in rows)
    exp = (f"<div class='plan-col'><div class='plan-h'><span class='num'>3</span><b>Expected metrics</b></div>"
           f"<table class='t mini'><thead><tr><th>eval metric</th><th>today</th><th>ship gate</th></tr></thead>"
           f"<tbody>{tbl}</tbody></table>"
           f"<div class='impact'><div><span class='pn'>{mtk / mn:.0%} → {tk_lo / mn:.0%}–{tk_hi / mn:.0%}</span>"
           f"<span class='pl'>Takeover rate, Mac after OS update</span></div>"
           f"<div><span class='pn'>{mtk} → {tk_lo:.0f}–{tk_hi:.0f}</span><span class='pl'>Takeovers in the 90-day window (Jun–Aug), today → expected</span></div>"
           f"<div><span class='pn'>≤ 5%</span><span class='pl'>Reopen guardrail (today 0/{len(st)})</span></div></div>"
           f"<p class='note'>Impact = {mn} conversations × (1 − {TARGET_RECALL:.0%} recall × self-fix success). Success "
           f"{s_lo:.0%}–{s_hi:.0%}: {ok}/{len(st)} confirmed, or {ok}/{int(st.path.isin(['employee confirmed fix', 'no confirmation']).sum())} "
           f"if the IT-posted-first cases are left out.</p>"
           f"<p class='note'>" + REPEAT_NOTE + "</p><span class='tag'>tracked after rollout</span></div>")
    return f"<div class='plan-grid'>{fix}{ev}{exp}</div>"


# ------------------------------------------------------------------ section
def build():
    v = frame()
    m = v[v.user_intent.eq(MAC)]
    n, tk = len(v), int(v.human_takeover.sum())
    mn, mtk = len(m), int(m.human_takeover.sum())
    no_fix = (~m.agent_steps).sum()
    steps = m[m.agent_steps]
    redundant = int((steps.human_takeover & steps.path.eq("employee confirmed fix")).sum())
    confirmed = int(steps.path.eq("employee confirmed fix").sum())
    s = Section("focus-vpn", "VPN after macOS updates: the agent knows the fix but escalates anyway",
                icon="network", boxed=True, lede=(
                    f"<b>vpn</b> is the largest failure area ({tk} takeovers in {n} conversations). "
                    f"{mtk} of those takeovers ({mtk / tk:.0%}) come from one intent, <i>{MAC}</i>. Everything below is "
                    "read from the transcript text (what the agent, the employee and IT actually wrote), not from "
                    "the LLM labels."))
    s.add(who_line(m, "Mac users after a macOS update, in every office and mostly on Slack. 89 of 90 transcripts name Mac or macOS. No VPN transcript mentions Windows, so Windows users cannot be assessed from this data."))
    s.add(kpis([("vpn conversations", n), ("takeovers", f"{tk} · {tk / n:.0%}"),
                ("Mac after OS update", f"{mn} · {mtk} takeovers"),
                ("agent gives no fix", f"{no_fix / mn:.0%}"),
                ("IT applies the same fix", f"{m[m.human_takeover].it_same_fix.mean():.0%}"),
                ("median wait for IT", f"{m.min_to_it.median():.0f} min")]))
    s.add(timeline_strip(m, "Mac after OS update"))

    s.add(grid(
        card("Where the takeovers are", fig_html(_intent_bars(v), 260),
             f"One intent drives the problem: <i>Mac after OS update</i> has {mtk}/{mn} takeovers "
             f"({mtk / mn:.0%}). Wi-Fi and Zscaler are small and mostly handled.", ic="chart-column"),
        card("What the agent did vs what happened (Mac after OS update)", fig_html(_action_sankey(m), 390),
             f"In {no_fix} of {mn} conversations the agent offers no fix and waits for IT. When it does give the "
             f"self-fix steps ({len(steps)}), {confirmed} employees confirm it works and none reopen, yet IT "
             f"still took over {int(steps.human_takeover.sum())} of them ({redundant} after the employee had "
             "already confirmed).", ic="route")))

    s.add(_evidence(m))

    s.add(flag(
        "<b>Root cause: a decision gap, not a capability gap.</b> The fix is known and documented: the agent gives it "
        f"correctly in {len(steps)} cases, and IT describes it as <i>“standard thing after macOS updates”</i>. "
        f"It needs no admin rights: {int(m.admin_block.sum())} employees mention a permission problem (the "
        "'managed Mac without admin rights' edge case is boilerplate attached to the intent, never observed). "
        "But the agent applies the fix only some of the time and routes the ticket to IT regardless."))

    s.add(grid(card("Intervention: make the known self-fix the agent's first answer", _plan(m), ic="target")))
    s.add(grid(
        card("How robust is this?", _robust(m),
             "The agent gives the steps in only a minority of cases in every office, month and enrichment version, "
             "and never on portal or Teams, so the behaviour is systematic, not a one-off. It also tracks the outcome: "
             "in August the agent gave the steps more often (33%) and takeover fell to 57%, from about 80% in June and "
             "July. <b>Sensitive:</b> the "
             f"self-fix path has only {len(steps)} cases, so its success rate is uncertain; takeover also counts "
             "IT posting after the issue was already fixed. <b>Would change the ranking:</b> evidence that most "
             "employees cannot complete the steps (e.g. blocked by MDM policy), or ticket data showing IT effort "
             "per case is trivial.", ic="scale")))
    return [s]
