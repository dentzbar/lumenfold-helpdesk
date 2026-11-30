"""Overview (entrance tab): how the report flows, the top 3 at a glance, what not to act on, data issues found."""
from common import Section, load_norm
from icons import icon

import s06_focus_vpn as vpn
import s07_focus_printing as prn
import s08_focus_password as pwd


def _a(href, text):
    return f"<a href='#{href}'>{text}</a>"


# ------------------------------------------------------------------ 1 · flow of the report
STEPS = [
    ("shield-check", "Data Processing", "processing/bronze", "Can we trust the data?",
     ["Bronze (raw data)", "Integrity &amp; bias", "Normalization", "Silver", "Method &amp; label trust"],
     "1,041 rows → 1,000 conversations; two LLM label versions mapped to one taxonomy; incident flagged."),
    ("lightbulb", "Insights", "insights/freq", "Where do failures concentrate?",
     ["Frequency vs failure", "Slack incident", "Don't act"],
     "Sub-categories ranked by system-fact failures; one vendor outage proven; two traps set aside."),
    ("target", "Top 3 opportunities", "focus/vpn", "Why do they fail, and what fixes it?",
     ["1 · VPN", "2 · Printing", "3 · Password reset"],
     "Transcript evidence → root cause → intervention → evaluation gate → expected metrics."),
    ("refresh-cw", "Continuous process", "process/detect", "How does this run every week?",
     ["1 · Detect &amp; validate", "2 · LLM vs human", "3 · Measure impact"],
     "Detection without trusting labels, LLM vs human review, measuring real impact."),
]


def _flow() -> str:
    out = []
    for k, (ic, name, href, q, subs, res) in enumerate(STEPS, 1):
        chips = "".join(f"<span class='chip'>{s}</span>" for s in subs)
        title = _a(href, name) if href else name
        out.append(f"<div class='ov-step'><div class='ov-top'><span class='ov-ic'>{icon(ic)}</span>"
                   f"<span class='ov-n'>{k}</span></div><div class='ov-name'>{title}</div>"
                   f"<div class='ov-q'>{q}</div><div class='chips'>{chips}</div><p class='ov-res'>{res}</p></div>")
        if k < len(STEPS):
            out.append("<div class='ov-arr'>→</div>")
    rules = ("<div class='ov-rules'>"
             "<span>⚖️ <b>Bad outcome</b> = human takeover OR reopened within 7 days OR 👎 (system facts, not LLM labels)</span>"
             "<span>🔍 Every finding is checked against what the agent, employee and IT actually wrote</span>"
             "<span>🚨 The Jul 20–24 Slack incident is kept out of trends and rankings</span>"
             f"<span>🧰 {_a('tools/main', 'Tools and LLM use')}</span></div>")
    return f"<div class='ov-flow'>{''.join(out)}</div>{rules}"


# ------------------------------------------------------------------ 2 · top 3 at a glance
def _top3() -> str:
    v = vpn.frame()
    m = v[v.user_intent.eq(vpn.MAC)]
    f = prn.focus(prn.frame())
    p = pwd.frame()
    c = p[p.user_intent == pwd.CONCUR]
    iv, ia, ic = vpn.impact(m), prn.impact(f), pwd.impact(c)
    cards = [
        ("network", "1 · VPN on a Mac after an OS update", "focus/vpn",
         f"{len(m)} conversations", f"{m.human_takeover.mean():.0%} taken over by IT",
         "Mac users after a macOS update, every office",
         ("Decision gap", "The agent knows the documented self-fix but gives it in only 24% of chats."),
         "Knowledge / decision: self-fix as the first answer",
         f"{iv['today']} → {iv['lo']:.0f}–{iv['hi']:.0f} takeovers",
         ("Robust", "Same in every office, month and label version; success rate rests on 22 cases.")),
        ("printer", "2 · One Berlin printer", "focus/printing",
         f"{len(f)} conversations", f"{f['any'].mean():.0%} taken over by IT",
         "One office, one device: floor 3 in Berlin, Mac and Windows",
         ("Infrastructure + integration", "It keeps dropping off the print server, and the agent cannot put it back."),
         "IT fixes the server; until then the agent can re-register the printer",
         f"{ia['today']} → {ia['lo']}–{ia['hi']} failures",
         ("Cause robust, effect assumed", "All 40 chats read; IT's fix is identical in 29/29. Assumes the agent's action works like IT's.")),
        ("key-round", "3 · Concur login inside password reset", "focus/password",
         f"{len(c)} conversations", f"{c['any'].mean():.0%} fail",
         "Anyone filing expenses in Concur, every office",
         ("Wrong knowledge", "The agent resets Okta every time; Concur has its own login."),
         "Knowledge correction + Concur reset action",
         f"{ic['today']} → {ic['lo']}–{ic['hi']} failures",
         ("Cause robust, impact uncertain", "35/35 wrong reset, 23/23 IT says “separate login”; but 13 of 23 reopened even after IT’s reset.")),
    ]
    out = []
    for ico, title, href, size, today, who, (rc, rc_t), fix, imp, (conf, conf_t) in cards:
        out.append(
            f"<div class='ov-card'><div class='ov-card-h'>{icon(ico)}<b>{_a(href, title)}</b></div>"
            f"<div class='ov-kv'><span>📦 Size</span><b>{size}</b></div>"
            f"<div class='ov-kv'><span>📉 Today</span><b>{today}</b></div>"
            f"<div class='ov-kv'><span>👥 Who</span><b>{who}</b></div>"
            f"<div class='ov-kv'><span>🧭 Root cause</span><b><span class='chip dark'>{rc}</span> {rc_t}</b></div>"
            f"<div class='ov-kv'><span>🛠️ Fix</span><b>{fix}</b></div>"
            f"<div class='ov-imp'><span>Expected, same 90 days</span><b>{imp}</b></div>"
            f"<div class='ov-kv'><span>🛡️ Confidence</span><b><span class='chip'>{conf}</span> {conf_t}</b></div></div>")
    return f"<div class='ov-cards'>{''.join(out)}</div>"


# ------------------------------------------------------------------ 3 · don't act + 4 · data issues
def _dont() -> str:
    items = [
        ("user-check", "application_access · 47 failures", "More than printing, but spread over 13 apps with no shared fix. The best slice "
                                                          "(seats) has 19 failures and is mostly Figma."),
        ("mail", "mailbox_access · 37 failures", "More than printing, but the takeover is the control: a manager approves, IT delegates. "
                                                "The agent does its part in 43 of 45 chats."),
    ]
    return ("<div class='ov-dont'>" + "".join(
        f"<div class='ov-d'>{icon(ic)}<div><b>{t}</b><p>{x}</p></div></div>" for ic, t, x in items)
        + f"</div><p class='note'>Also set aside: the Slack spike (70 chats, a one-off vendor outage). Details: {_a('insights/dontact', 'Insights › Don’t act')}.</p>")


def _issues() -> str:
    d = load_norm()
    rows = [
        ("CSV and JSONL", "identical (1,041 rows)", "used the JSONL", "processing/bias"),
        ("Duplicate conversation IDs", "41 re-enrichments", "kept the latest → 1,000", "processing/bias"),
        ("Enrichment version break, Jul 11", "v1.1.0 → v2.0.0, new taxonomy", "mapped v1 → v2 (no bias left, p ≈ 0.6)",
         "processing/norm"),
        ("Slack notifications incident", f"{int(d.is_incident.sum())} conversations, Jul 20–24",
         "flagged (is_incident), excluded from trends", "insights/slack"),
        ("LLM “resolved” label", "Concur 32/35 and Slack 8/70 marked resolved", "outcomes from system facts only",
         "focus/password"),
        ("Takeover counts redundant IT posts", "IT posts after the employee confirmed a fix",
         "read in transcripts; noted in VPN and password", "focus/vpn"),
        ("Employee / agent roles swapped", "25 of 1,000 transcripts", "kept as-is; noted when quoting",
         "processing/method"),
        ("Low volume Aug 8–16", "25 chats in 9 days; cause unknown", "mix differs: password_reset 40% vs 19% (p = 0.02), Austin 56% vs 39% (p = 0.10); takeover similar (32% vs 37%). Kept: it holds 0 VPN-Mac, 3 Concur and 2 Berlin-printer chats. Comparison excludes the Slack incident",
         "insights/freq"),
    ]
    tr = "".join(f"<tr><td><b>{a}</b></td><td>{b}</td><td>{c}</td><td>{_a(h, 'view')}</td></tr>" for a, b, c, h in rows)
    return ("<table class='t'><thead><tr><th>issue</th><th>size</th><th>how we handled it</th><th></th></tr></thead>"
            f"<tbody>{tr}</tbody></table>")


def build():
    return [
        Section("ov-flow", "How this report works", icon="compass", lede=(
            "Four steps, left to right: make the data trustworthy, find where failures concentrate, explain them from "
            "the transcripts, then design the loop that keeps doing it. Click a step to jump there."), blocks=[_flow()]),
        Section("ov-top3", "The top 3 opportunities at a glance", icon="target", lede=(
            "Each is a recurring gap with a specific fix, checked against the transcripts. Impact is what the same "
            "90 days would have looked like with the fix live."), blocks=[_top3()]),
        Section("ov-dont", "Looks important, but not worth acting on", icon="circle-slash", blocks=[_dont()]),
        Section("ov-issues", "Data issues we found and how we handled them", icon="triangle-alert", lede=(
            "Problems in the data itself, and what we did about each so the numbers above hold."), blocks=[_issues()]),
    ]
