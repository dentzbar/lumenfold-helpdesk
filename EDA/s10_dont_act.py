"""Insights › Don't act: application_access and mailbox_access have more failures than printing. Why we skip them anyway.

Supporting: distribution_list (same shape as mailbox), the Slack incident (own tab), generic resets (password section).
"""
import re

from common import Section, card, flag, grid, load_norm
from s06_focus_vpn import _chat
import appaccess_rules as app_rules
import s07_focus_printing as printing

T, R = "human_takeover", "reopened_within_7d"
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


def _cmp(d, app_, prn) -> str:
    mail = d[d.sub_category_norm == "mailbox_access"]
    def row(name, x, kind, causes, means, lever, verdict):
        fails = int((x[T] | x[R]).sum())
        return (f"<tr><td><b>{name}</b></td><td>{fails} / {len(x)}</td><td>{kind}</td><td>{causes}</td><td>{means}</td>"
                f"<td>{int(x[R].sum())}/{len(x)} ({x[R].mean():.0%})</td><td>{lever}</td><td>{verdict}</td></tr>")
    skip, act = "<span class='badge drop'>skip</span>", "<span class='badge keep'>act</span>"
    return ("<table class='t'><thead><tr><th></th><th>taken over or reopened</th><th>what it is</th><th>causes</th><th>what a takeover means</th>"
            "<th>reopened</th><th>what it would take</th><th></th></tr></thead><tbody>"
            + row("application_access", app_, "a request", f"{app_.user_intent.nunique()} apps, no shared fix", "IT grants access, often after approval",
                  "one integration per app", skip)
            + row("mailbox_access", mail, "a request", "one, and it is a control", "a manager approves, IT delegates",
                  "write access to mailbox permissions", skip)
            + row("printing (BER-3F)", prn, "a fault", "one printer, one server", "IT repairs the same fault again", "fix one server, or one action", act)
            + "</tbody></table>")


def _app(a) -> str:
    A, o = a[a.kind == "A"], a[a.kind != "A"]
    by = a.groupby("user_intent")["any"].sum().sort_values(ascending=False)
    op = a[a[T]].conversation_content.apply(_text, role="it_operator")
    y = A[A[T] & A.it_after_approval]
    ex = y.loc[y.conversation_content.str.len().sort_values().index[0]]
    return (
        f"<p><span class='badge drop'>don't act</span> <b>Looks like:</b> the second-largest failure group: {int(a['any'].sum())} of {len(a)} "
        "taken over or reopened.</p>" + _bullets([
            ("🧩", f"<b>It is not one problem.</b> The failures spread over {int((by > 0).sum())} apps. The largest, Figma, has {int(by.iloc[0])}; "
                   f"the next, {int(by.iloc[1])} and {int(by.iloc[2])}. Each needs its own owner and integration."),
            ("🪑", f"<b>The best slice is small.</b> Seats and licenses: {len(A)} chats, {int(A['any'].sum())} failures, 24 of them chats about Figma. "
                   "IT assigns the seat by hand after approval. Automating it is sensible but removes at most 19 failures, against 29 for one printer."),
            ("👤", f"<b>The rest has no agent cause we could find.</b> {len(o)} chats, {int(o['any'].sum())} failures. The request goes to an owner or "
                   f"approver who never appears in the thread. IT then posts a bare “Done” in {int(op.str.contains(r'(?:[?]|confirm[.]|now[.]) done[.]').sum())} of the {len(op)} takeovers, "
                   "so the transcript cannot say why it stepped in."),
            ("🧪", "<b>We tried to make it work.</b> Patterns A, B and C: A held up, but B and C turned out to be the same kind of request, "
                   "and “closed while pending” shrank from 49 to 26 chats, with 4 reopens, once checked. Too weak to build on."),
            ("🔁", "<b>Worth keeping:</b> in 8 seat chats the agent says the seat is assigned automatically, and in 6 of them IT posts the assignment. "
                   "A cheap wording check with IT, not a top-3 project. <b>Would change our mind:</b> Figma seat volume growing, or an "
                   "identity tool that provisions many apps through one integration."),
        ]) + "<p class='note'><b>Transcript (seat):</b></p>" + _chat(ex.conversation_content, ("Request sent", "Approval came through", "editor seat assigned")))


def _mail(d) -> str:
    m = d[d.sub_category_norm == "mailbox_access"]
    l = d[d.sub_category_norm == "distribution_list"]
    ag = m.conversation_content.apply(lambda c: " ".join(x["content"] for x in c if x["actor_role"] != "it_operator"))
    op = m[m[T]].conversation_content.apply(_text, role="it_operator")
    both = int((ag.str.contains("pprov") & ag.str.contains("INC-")).sum())
    ok = m[m[T] & m.conversation_content.apply(_confirmed_after_it)]
    ex = ok.loc[ok.conversation_content.str.len().sort_values().index[0]]
    down = m[m.feedback_rating == "thumbs_down"]
    return (
        f"<p><span class='badge drop'>don't act</span> <b>Looks like:</b> one of the worst rates in the data: {int((m[T] | m[R]).sum())} of {len(m)} "
        f"taken over or reopened ({(m[T] | m[R]).mean():.0%}).</p>" + _bullets([
            ("🔐", "<b>The takeover is the control.</b> Reading someone else's mail needs a manager's approval, then an Exchange delegation. "
                   f"In all {int(op.str.contains('delegation added|added you as a member').sum())} of {len(op)} takeovers IT does exactly that step."),
            ("✅", f"<b>The agent already does its part.</b> In {both} of {len(m)} chats it routes the approval and opens the ticket. There is no "
                   "wrong answer to correct and no missing article to write."),
            ("🙂", f"<b>Little comes back.</b> {int(m[R].sum())} of {len(m)} reopen ({m[R].mean():.0%}, vs {d[~d.is_incident][R].mean():.0%} overall). Not perfect: "
                   f"{len(down)} 👎, two of them “still broken”."),
            ("⚖️", "<b>The honest counter-argument:</b> automating the delegation could remove up to 37 takeovers, more than printing. But it "
                   "gives the agent write access to mailbox permissions, where one mistake exposes private mail, to save a step that "
                   "already works. Printing's worst case is a printer re-registered needlessly."),
            ("🔁", "<b>Would change our mind:</b> IT minutes per ticket (not in the data), an approval record the system can verify, or volume "
                   "growing (16, 22, 7 a month, so no sign of it)."),
        ]) + f"<p class='note'><b>Same shape:</b> distribution_list, {int(l[T].sum())}/{len(l)} taken over. IT creates every Google Group, "
        f"and the agent says so.</p><p class='note'><b>Transcript:</b></p>" + _chat(ex.conversation_content, ("approval", "ticket", "Delegation added", "showing up now")))


def build():
    d = load_norm()
    a, prn = app_rules.frame(), printing.focus(printing.frame())
    s = Section("dont-act", "Bigger than printing, and still not worth acting on", icon="circle-slash", boxed=True, lede=(
        "Two groups have <b>more failures than printing</b>, and we skip both. We rank by <b>what one change can fix</b>, "
        "not by failure count. A takeover can mean the agent failed, or that a person did a step that must be done by a person; the "
        "transcripts tell which."))
    s.add(grid(card("Why a smaller group made the top 3", _cmp(d, a, prn),
                    "Same metric for all three rows. “Request” and “fault” follow ticket_type (100% consistent in each row) and were confirmed in "
                    "the transcripts.", ic="scale")))
    s.add(grid(card("1 · application_access", _app(a), ic="user-check"), card("2 · mailbox_access", _mail(d), ic="mail")))
    s.add(flag(
        "<b>The rule:</b> act when <b>one cause</b> produces the failures, the takeover is <b>not a control</b>, and <b>one change</b> removes it at "
        "acceptable risk. VPN, Concur and BER-3F pass all three. application_access fails the first, mailbox_access the second.<br>"
        f"<b>Also set aside:</b> {_link('insights/slack', 'the Slack spike')} (70 chats, a one-off vendor outage) and "
        f"{_link('focus/password', 'generic-reset takeovers')} (IT redoes a finished reset)."))
    return [s]
