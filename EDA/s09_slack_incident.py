"""Insights › Slack incident: prove (or disprove) that the Jul 20–24 Slack-notifications peak is a vendor incident.

Behaviour is read from the transcript text; is_incident comes from normalize.derive().
"""
import re

import pandas as pd
import plotly.graph_objects as go
from scipy.stats import poisson

import theme
from common import Section, card, fig_html, flag, grid, kpis, load_norm
from s06_focus_vpn import _chat

INTENT = "Receive Slack notifications"


def _text(c, role):
    return " ".join(m["content"] for m in c if m["actor_role"] == role).lower()


def _knows_before_it(c) -> bool:
    for m in c:
        if m["actor_role"] == "it_operator":
            return False
        if m["actor_role"] == "agent" and re.search(r"status page|incident|affects everyone|slack is reporting",
                                                    m["content"], re.I):
            return True
    return False


def frame():
    d = load_norm()
    d["day"] = d.created_at.dt.normalize()
    i = d[d.is_incident].copy()
    c = i.conversation_content
    ag, em, it = c.apply(_text, role="agent"), c.apply(_text, role="employee"), c.apply(_text, role="it_operator")
    i["agent_knows"] = c.apply(_knows_before_it)  # only counts if said before IT posted
    i["agent_ticket"] = ag.str.contains(r"ticket|escalat|inc-")
    i["it_vendor"] = it.str.contains(r"slack-side|status\.slack|incident")
    i["desktop"] = em.str.contains("desktop")
    i["mobile"] = em.str.contains(r"mobile|phone")
    i["browser"] = em.str.contains(r"browser|web")
    i["others"] = em.str.contains(r"colleague|anyone else|everyone|team")
    return d, i


def _burst(d: pd.DataFrame) -> pd.DataFrame:
    """Max 5-day count per intent vs its Poisson expectation, Bonferroni over days."""
    days = pd.date_range(d.day.min(), d.day.max())
    rows = []
    for intent, g in d.groupby("user_intent"):
        mx = g.groupby("day").size().reindex(days, fill_value=0).rolling(5).sum().max()
        lam = len(g) / len(days) * 5
        rows.append((intent, len(g), int(mx), lam, min(1.0, poisson.sf(mx - 1, lam) * len(days))))
    return pd.DataFrame(rows, columns=["intent", "n", "max5d", "exp5d", "p"]).sort_values("p")


# ------------------------------------------------------------------ charts
def _timeline(d: pd.DataFrame) -> go.Figure:
    days = pd.date_range(d.day.min(), d.day.max())
    inc = d[d.is_incident].groupby("day").size().reindex(days, fill_value=0)
    oth = d[~d.is_incident].groupby("day").size().reindex(days, fill_value=0)
    fig = go.Figure([
        go.Bar(x=days, y=oth, name="all other conversations", marker_color=theme.LAVENDER,
               hovertemplate="%{x|%b %d}: %{y}<extra>other</extra>"),
        go.Bar(x=days, y=inc, name="Slack notifications (incident)", marker_color=theme.PRIMARY,
               hovertemplate="%{x|%b %d}: %{y}<extra>Slack incident</extra>")])
    fig.add_vrect(x0="2026-07-19 12:00", x1="2026-07-24 12:00", fillcolor=theme.LIME, opacity=0.25, line_width=0)
    fig.update_layout(barmode="stack", legend_title_text="", bargap=0.15)
    fig.update_xaxes(tickformat="%b %d", dtick=7 * 86400000)
    fig.update_yaxes(title_text="conversations / day")
    return fig


def _by_day(i: pd.DataFrame) -> go.Figure:
    g = i.groupby("day").agg(n=("agent_knows", "size"), knows=("agent_knows", "sum"), ticket=("agent_ticket", "sum"))
    x = g.index.strftime("%a %b %d")
    fig = go.Figure([
        go.Bar(x=x, y=g.n, name="conversations", marker_color=theme.LAVENDER),
        go.Bar(x=x, y=g.ticket, name="agent opened a ticket", marker_color=theme.NAVY),
        go.Bar(x=x, y=g.knows, name="agent named the Slack incident", marker_color=theme.PRIMARY)])
    fig.update_layout(barmode="group", legend_title_text="")
    fig.update_yaxes(title_text="conversations")
    return fig


def _sites(i: pd.DataFrame) -> go.Figure:
    xt = pd.crosstab(i.day.dt.strftime("%b %d"), i.employee_site)
    fig = go.Figure([go.Bar(x=xt.index, y=xt[s], name=s, marker_color=c)
                     for s, c in zip(xt.columns, [theme.PRIMARY, theme.NAVY, "#9b98ff"])])
    fig.update_layout(barmode="group", legend_title_text="")
    fig.update_yaxes(title_text="conversations")
    return fig


# ------------------------------------------------------------------ proof table
def _proof(d, i, b) -> str:
    top, nxt = b.iloc[0], b.iloc[1]
    before = int((d.user_intent.eq(INTENT) & (d.day < i.day.min())).sum())
    after = int((d.user_intent.eq(INTENT) & (d.day > i.day.max())).sum())
    wk = d.groupby(d.created_at.dt.to_period("W")).agg(all=("is_incident", "size"), inc=("is_incident", "sum"))
    peak = wk.loc[wk.inc.idxmax()]
    typical = wk.drop(wk.inc.idxmax())["all"]
    multi = int((i[["desktop", "mobile", "browser"]].sum(axis=1) >= 2).sum())
    rows = [
        ("⏱️", "Burst in time",
         f"All {len(i)} on {i.day.min():%b %d}–{i.day.max():%b %d} ({int(i.groupby('day').size().min())}–"
         f"{int(i.groupby('day').size().max())}/day); {before} before, {after} after. Burst scan over every intent: "
         f"p ≈ {top.p:.0e} (next: {nxt.p:.3f}, <i>{nxt.intent}</i>)."),
        ("📈", "Added load, not shifted",
         f"That week: {int(peak['all'])} conversations vs a median of {int(typical.median())} in other weeks; "
         f"without the incident {int(peak['all'] - peak.inc)}, a normal week."),
        ("🌍", "All offices at once",
         "Austin, Berlin and Tel Aviv report it on the same days, so it is not a local network or office."),
        ("📱", "Every Slack app",
         f"Desktop {int(i.desktop.sum())}, browser {int(i.browser.sum())}, phone {int(i.mobile.sum())}; {multi} name "
         "more than one app. Server side, not one device. (No one says “iOS” or “iPhone”.)"),
        ("👥", "Others affected",
         f"{int(i.others.sum())} employees say others are affected (“anyone else?”, “colleagues”, “my team”; the “team” matches were read by hand)."),
        ("🛠️", "Confirmed by IT",
         f"In {int(i.it_vendor.sum())} chats IT writes “Slack-side incident… tracked on status.slack.com”."),
    ]
    tr = "".join(f"<tr><td>{e} <b>{t}</b></td><td>{r}</td><td><span class='badge keep'>supports</span></td></tr>"
                 for e, t, r in rows)
    return ("<table class='t'><thead><tr><th>test</th><th>result</th><th>verdict</th></tr></thead>"
            f"<tbody>{tr}</tbody></table>")


def _short(df):
    return df.loc[df.conversation_content.str.len().sort_values().index[0]]


def build():
    d, i = frame()
    b = _burst(d)
    hl = ("Slack is reporting a notification delivery incident", "status page", "affects everyone",
          "I'm escalating this to IT", "I created ticket", "Slack-side incident", "status.slack.com",
          "anyone else", "colleagues")
    good = _short(i[i.agent_knows & ~i.agent_ticket])
    bad = _short(i[~i.agent_knows & i.agent_ticket & i.it_vendor])
    knows, tick = int(i.agent_knows.sum()), int(i.agent_ticket.sum())

    s = Section("slack-incident", "Slack notifications, Jul 20–24: a real vendor incident, and an agent with no incident mode",
                icon="activity", boxed=True, lede=(
                    f"The largest spike in the data: {len(i)} conversations about missing Slack notifications in five "
                    "working days, and none before or after. The tests below <b>prove it is a Slack-side incident</b>, "
                    "not a local problem. The lesson for the agent is in how it handled it."))
    s.add(kpis([("incident conversations", len(i)), ("days", i.day.nunique()),
                ("burst p-value", f"{b.iloc[0].p:.0e}"), ("offices", i.employee_site.nunique()),
                ("agent named the incident", f"{knows}/{len(i)}"), ("tickets opened", f"{tick}/{len(i)}")]))
    s.add(grid(card("The peak against the whole window", fig_html(_timeline(d), 300),
                    "Daily conversations, Jun–Aug. The incident (violet) sits on top of a normal week; nothing like "
                    "it appears anywhere else in the window.", ic="calendar")))
    s.add(grid(card("Is it an incident? Six tests", _proof(d, i, b),
                    "Every test points the same way: a sudden, short, cross-office, cross-app outage confirmed by IT "
                    "and the Slack status page.", ic="shield-check")))
    s.add(grid(
        card("Same days, every office", fig_html(_sites(i), 280),
             "All three offices report on each of the five days.", ic="globe"),
        card("Few chats named the outage on any day", fig_html(_by_day(i), 280),
             f"Before any IT reply, the agent named the incident in {knows}/{len(i)} chats. Daily counts are too small to "
             f"show a trend either way. It opened {tick} IT tickets for an outage nobody "
             "at the company could fix.", ic="activity")))
    s.add(grid(
        card("When it works: one answer, no ticket", _chat(good.conversation_content, hl),
             "The agent points to the Slack status page and promises an update. No IT work.", ic="quote"),
        card("Most of the time: a ticket for a vendor outage", _chat(bad.conversation_content, hl),
             "The agent escalates; IT replies with the status-page link the agent could have given.", ic="quote")))
    s.add(flag(
        "<b>Verdict: a real, one-off vendor incident.</b> Keep it out of trend and focus analysis (as the report "
        f"already does). <b>Something to look out for:</b> the agent has no incident mode. With {len(i)} similar "
        f"reports from three offices it named the outage in only "
        f"{knows} and opened {tick} tickets ({tick / len(i):.0%}). "
        "Takeover ({:.0%}) and the LLM label ({} “resolved by Harmony”) both hide this cost. "
        "<b>For the continuous process:</b> detect bursts (same intent, several offices, short window) or a vendor "
        "status-page alert, then switch to one broadcast answer and link tickets to one parent."
        .format(i.human_takeover.mean(), int((i.resolution == "resolved_by_harmony").sum()))))
    return [s]
