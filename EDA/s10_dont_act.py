"""Insights › Don't act: two patterns that look important at first, and why we would not act on them.

Headliners: the Slack incident (largest spike) and mailbox_access + distribution_list (highest failure rates).
Supporting notes link to the smaller "don't act" cards inside the focus sections.
"""
import re

import pandas as pd

from common import Section, card, flag, grid, load_norm
from s06_focus_vpn import _chat

T, R = "human_takeover", "reopened_within_7d"
HAND_OFF = ("mailbox_access", "distribution_list")
OK = re.compile(r"thank|showing|working|great|perfect", re.I)


def _text(c, role):
    return " ".join(m["content"] for m in c if m["actor_role"] == role).lower()


def _confirmed_after_it(c) -> bool:
    seen = False
    for m in c:
        if m["actor_role"] == "it_operator":
            seen = True
        elif seen and m["actor_role"] == "employee" and OK.search(m["content"]):
            return True
    return False


def _bullets(items) -> str:
    return "<ul class='plan'>" + "".join(
        f"<li><span class='em'>{e}</span><span>{t}</span></li>" for e, t in items) + "</ul>"


def _link(href, text):
    return f"<a href='#{href}'>{text}</a>"


def _slack(d: pd.DataFrame) -> str:
    i = d[d.is_incident]
    rank = d[~d.sub_category_norm.isin(["complaint"])].groupby("user_intent").size().rank(ascending=False)
    return (
        "<p><span class='badge drop'>don't act</span> <b>Looks like:</b> the largest spike in the data: "
        f"{len(i)} conversations in five days, enough to make it intent #{int(rank.get('Receive Slack notifications', 0))} "
        f"of {len(rank)} for the whole 90 days; {i[T].mean():.0%} takeover, "
        f"{int(i.ticket_created.sum())} tickets created.</p>"
        + _bullets([
            ("⏱️", f"<b>One-off:</b> all {len(i)} on Jul 20–24, none before or after (burst p ≈ 1e-59)."),
            ("🌍", "<b>Vendor-side:</b> all three offices and every Slack app at once; IT confirms "
                   "“Slack-side incident… status.slack.com”."),
            ("🚫", "<b>No knowledge or integration change fixes it:</b> the outage ended on its own. A KB article "
                   "about missing Slack notifications would be wrong the rest of the time."),
            ("🔭", "<b>What we keep:</b> the agent's lack of an incident mode goes to the continuous-process design "
                   "(burst detection → one broadcast answer, one parent ticket), not to the top 3."),
        ])
        + f"<p class='note'>Full proof: {_link('insights/slack', 'Insights › Slack incident')}.</p>")


def _hand_off(d: pd.DataFrame) -> str:
    rows, ex = [], None
    for sub in HAND_OFF:
        m = d[d.sub_category_norm == sub]
        ag = m.conversation_content.apply(_text, role="agent")
        conf = m.conversation_content.apply(_confirmed_after_it)
        rows.append({"sub-category": sub, "n": len(m), "takeover": f"{m[T].mean():.0%}",
                     "reopen 7d": f"{m[R].mean():.0%}",
                     "👎": int((m.feedback_rating == "thumbs_down").sum()),
                     "agent collects approval / details": f"{ag.str.contains('approv|manager|owner|members').mean():.0%}",
                     "employee confirms after IT": f"{conf.sum()}/{int(m[T].sum())}"})
        if sub == "mailbox_access":
            ok = m[m[T] & conf]
            ex = ok.loc[ok.conversation_content.str.len().sort_values().index[0]]
    t = pd.DataFrame(rows)
    tbl = t.to_html(index=False, classes="t mini", border=0, escape=False)
    d_any = (d[T] | d[R] | (d.feedback_rating == "thumbs_down")).mean()
    hl = ("needs manager approval", "requested approval", "opened ticket", "Approval received",
          "Added you as a member", "showing up now")
    return (
        "<p><span class='badge drop'>don't act</span> <b>Looks like:</b> the worst sub-categories in the data, "
        f"takeover 82% and 92% vs {d[T].mean():.0%} overall, top-right in the frequency vs failure plot.</p>"
        + tbl
        + _bullets([
            ("🧩", "<b>The takeover is the design, not a failure:</b> shared mailboxes need manager approval and an "
                   "Exchange delegation; Google Groups are created by IT in the admin console. The agent says so and "
                   "cannot do either step."),
            ("✅", "<b>The agent does its part right:</b> it asks for the details it needs and opens a ticket "
                   "(mailbox 42/45, lists 25/25); for mailboxes it also handles the manager approval (43/45)."),
            ("🙂", f"<b>Most do not come back, but not everyone is happy:</b> 3 of 70 reopen; 30 of the 60 taken over confirm it works; 6 leave a 👎 (two say “still broken”) against 1 👍. Overall bad-outcome "
                   f"rate is {d_any:.0%}, here it is mostly the designed hand-off."),
            ("🔁", "<b>Would change our mind:</b> IT time per ticket that is large, or growing volume. Then automate "
                   "Exchange delegation after approval, the same integration as application access pattern A."),
        ])
        + (f"<p class='note'><b>Transcript:</b></p>{_chat(ex.conversation_content, hl)}" if ex is not None else ""))


def build():
    d = load_norm()
    s = Section("dont-act", "Not worth acting on: the biggest spike and the worst failure rates",
                icon="circle-slash", boxed=True, lede=(
                    "Two patterns that look like top priorities at first sight. Read against the transcripts, one is a "
                    "one-off vendor outage and the other is a designed human hand-off that already works. Acting on "
                    "either would cost IT time without improving outcomes."))
    s.add(grid(card("1 · The Slack notifications spike", _slack(d), ic="activity"),
               card("2 · mailbox_access and distribution_list", _hand_off(d), ic="mail")))
    s.add(flag(
        "<b>Supporting notes</b> (smaller, inside the focus sections): "
        f"{_link('focus/appaccess', 'other approver-routed access requests (B and C)')}: IT fulfils them when no owner answers in the thread; "
        f"{_link('focus/password', 'generic-reset takeovers')}: IT redoes a reset the agent already finished. "
        "Both are IT workflow, not agent behaviour."))
    return [s]
