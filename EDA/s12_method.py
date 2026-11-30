"""Data Processing › Method & label trust: how far each LLM field is trusted, how issues were grouped, rule spot-checks."""
import pandas as pd
import plotly.graph_objects as go

import theme
from common import Section, card, fig_html, flag, grid, load_norm

T, R = "human_takeover", "reopened_within_7d"
BADGE = {"use": "<span class='badge keep'>use</span>", "care": "<span class='badge'>with care</span>",
         "no": "<span class='badge drop'>don't use</span>"}


def _tbl(head, rows) -> str:
    return ("<table class='t'><thead><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr></thead><tbody>"
            + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</tbody></table>")


def _resolution(d):
    order = ["resolved_by_harmony", "escalated", "unresolved", "unknown"]
    g = d.assign(x=d[T] | d[R]).groupby("resolution").agg(n=("x", "size"), bad=("x", "sum")).loc[order]
    fig = go.Figure([
        go.Bar(y=order, x=g.bad, name="taken over or reopened", orientation="h", marker_color=theme.NAVY, text=g.bad),
        go.Bar(y=order, x=g.n - g.bad, name="neither", orientation="h", marker_color=theme.LAVENDER, text=g.n - g.bad)])
    fig.update_layout(barmode="stack", legend_title_text="")
    fig.update_yaxes(autorange="reversed")
    r = g.loc["resolved_by_harmony"]
    return fig, int(r.bad), int(r.n)


def _trust(d, bad, n) -> str:
    esc = d[d.resolution == "escalated"]
    has_it = d.conversation_content.apply(lambda c: any(m["actor_role"] == "it_operator" for m in c))
    rated = d[d.feedback_rating.isin(["thumbs_up", "thumbs_down"])]
    dn = {s: (int((x.feedback_rating == "thumbs_down").sum()), len(x)) for s, x in rated.groupby("sentiment")}
    tk = d.groupby("sentiment")[T].mean()
    return _tbl(["field", "source", "how we checked", "verdict", "how we used it"], [
        ("<b>human_takeover</b>", "ticket system", f"IT turn in the transcript agrees in {int((has_it == d[T]).sum())}/{len(d)}",
         BADGE["use"], "outcome; can include IT posts after the fix already worked"),
        ("<b>reopened_within_7d</b>", "ticket system", "cannot be checked: no reopen reason or follow-up text", BADGE["care"],
         "outcome, read separately from takeover"),
        ("<b>category / sub_category</b>", "LLM", "v1 and v2 taxonomies differ; after mapping, no version difference (p ≈ 0.6). "
         "Concur is hidden inside password_reset", BADGE["care"], "only *_norm, always split by intent"),
        ("<b>user_intent</b>", "LLM", f"{d.user_intent.nunique()} values, 50 appear in both versions; hand reading found 2 clear "
         "mismatches (a Zscaler chat under Jira, a lockout under Slack)", BADGE["care"], "grouping unit, confirmed in transcripts"),
        ("<b>resolution</b>", "LLM", f"{bad}/{n} ({bad / n:.0%}) “resolved by Harmony” were taken over or reopened; "
         f"“escalated” = ticket created in {int(esc.ticket_created.sum())}/{len(esc)}, but IT appears in {int(esc[T].sum())}",
         BADGE["no"], "never an outcome; shown only as a contrast (Insights hover, Concur, Slack)"),
        ("<b>sentiment</b>", "LLM", f"takeover {tk['negative']:.0%} / {tk['neutral']:.0%} / {tk['positive']:.0%} "
         f"(neg/neu/pos); 👎 share {dn['negative'][0]}/{dn['negative'][1]} negative, {dn['neutral'][0]}/{dn['neutral'][1]} neutral",
         BADGE["no"], "tested as a metric in Insights, then dropped from the ranking"),
        ("<b>entities</b>", "LLM", "11 entities change with extractor version, not reality; 1 real change (the Slack incident)", BADGE["care"],
         "used in Integrity &amp; bias and Normalization to separate extractor drift from real change; not counted across versions, and not used in the top 3"),
        ("<b>resolution_insights, solution_steps</b>", "LLM", "derived tags match across versions (p 0.50 / 0.11); no-difference is weak evidence of accuracy",
         BADGE["care"], "used: they build resolver, act_* tags and is_incident (65 of 70 rows; the other 5 by intent + date)"),
        ("<b>edge_cases, required_information</b>", "LLM", "100% determined by intent, so boilerplate, not observation", BADGE["no"],
         "checked in Normalization; the VPN admin-rights edge case was tested against transcripts and never seen"),
        ("<b>transcript</b>", "raw", "25/1,000 have employee and agent roles swapped", BADGE["use"], "final evidence; role rules miss those 25"),
    ])


def build():
    d = load_norm()
    fig, bad, n = _resolution(d)
    s1 = Section("label-trust", "How far do we trust each field?", icon="scale", lede=(
        "Each LLM field is checked against something it did not produce: ticket facts, feedback, or the transcript."))
    s1.add(grid(card("“Resolved” according to the LLM vs what happened next", fig_html(fig, 260),
                     f"{bad} of {n} conversations labelled “resolved by Harmony” ({bad / n:.0%}) were taken over by IT or "
                     "reopened within 7 days.", ic="chart-column")))
    s1.add(grid(card("Verdict per field", _trust(d, bad, n),
                     "System facts and transcripts decide the findings. LLM fields group conversations and flag the incident, which the transcripts then confirm.", ic="shield-check")))
    s2 = Section("method", "How recurring issues were found and checked", icon="layers", lede=(
        "From different wordings of the same problem to groups we are willing to act on."))
    s2.add(grid(card("Steps", _tbl(["step", "what we did", "why the group is reliable (or not)"], [
        ("1 · Same topic, two taxonomies", "mapped v1 labels to v2, using intent where a label split",
         "1:1 mappings agree with intent 100%; no version difference left without the incident"),
        ("2 · Rank", "sub-categories by takeover or reopen count", "system facts, not labels; Slack incident set apart"),
        ("3 · Split by intent", "sub-category × user_intent", "this exposed Concur (89% fail) inside password_reset (26%)"),
        ("4 · Read the transcripts", "what agent, employee and IT wrote, turned into keyword rules", "hand-read samples below"),
        ("5 · Look for shared shapes", "16 app intents regrouped by what must happen after approval",
         "did not hold up well enough (below), so application_access is in Don’t act"),
        ("6 · Ask what one change could fix", "one cause? is the takeover a control? one change?", "printing passes; application_access and mailbox_access do not"),
        ("7 · Stability", "office, version and month tables in each section", "VPN and Concur hold everywhere; printing is one device by nature"),
    ]), "Wording differences are handled by intent first, then checked in the text.", ic="route")))
    s2.add(grid(card("Transcript spot-check of the keyword rules", _tbl(
        ["rule", "sample read", "correct", "what it means"], [
            ("VPN: agent gave the self-fix / did not", "20 (10 + 10)", "<b>20/20</b>", "reliable"),
            ("Concur: agent reset Okta", "12 of 35", "<b>12/12</b>", "reliable"),
            ("Printing: BER-3F, workaround, IT server fix, confirmation", "all 40", "<b>40/40</b>", "full read; the first pass missed 1 of 5 workaround chats because its roles are swapped, so the rules now ignore roles"),
            ("App access A: seat or license", "12 of 31", "<b>12/12</b>", "holds, but small; in one chat the agent itself says it assigned the seat"),
            ("App access B: owner / admin permission", "12 of 49", "<b>11/12</b>", "one chat is about Zscaler (wrong intent label)"),
            ("App access C: “other”", "12 of 40", "<b>0/12</b>", "9 are approver-routed like B, 3 are role-swapped: B and C are one group"),
            ("Closed while pending (first version)", "12 of 49", "<b>7/12</b>", "5 had already been fulfilled by IT. Rule fixed: 49 → 26 chats"),
        ]), "Read by Claude Code: fixed random samples (all 40 for printing), single reader, not a blind human check. 12/12 still allows up to about a "
            "24% error rate (95% Wilson CI).", ic="list-checks")))
    s2.add(flag("<b>What this changes:</b> the three findings rest on rules that hold up. "
                "Application access did not survive this check and moved to <b>Don’t act</b>."))
    return [s1, s2]
