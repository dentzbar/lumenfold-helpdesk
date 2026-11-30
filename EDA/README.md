# EDA

One script per step, all rendered into a single tabbed report: [`output/eda_report.html`](output/eda_report.html).

```bash
.venv/bin/python EDA/build_report.py
```

Add a step: create `sNN_<name>.py` with `build() -> Section | list[Section]`, then register it in `TABS` in `build_report.py`.

## Plan and checklist

- [x] **s00 Data integrity** (Data Processing › Integrity & bias): CSV = JSONL (use JSONL); 41 duplicate IDs (re-enrichments, keep latest); taxonomy break at the enrichment version change on 2026-07-11.
- [x] **s01 Distributions** (Data Processing › Bronze (raw data)): every column with stats and a plot, coloured by enrichment version. Raw data only, no interpretation.
- [x] **s02 Version bias** (Data Processing › Integrity & bias): each column vs the expected 43.1/56.9 split, with ±pp per value and a 95% CI. Result: system controls and LLM judgments (sentiment, resolution, interest, ticket_type) are unbiased. Differences come from (1) renamed labels in category and sub_category, (2) finer-grained entities in v2, (3) paraphrased free text, (4) a real Slack-notifications incident on Jul 20–24.
- [x] **s03 Normalise v1 → v2** (Data Processing › Normalization):
  - [x] entities: extracted vs mentioned in the transcript over time. 11 extraction changes, 6 inferred, 1 real (Slack incident), 12 stable. Don't compare raw entities across periods.
  - [x] category/sub_category crosswalk in `normalize.py`: 309 1:1 renames, 122 split by intent, 36 v2 "Express frustration" rows fixed to complaint. 1:1 intent agreement 100%; no version bias left without the incident (p ≈ 0.6).
  - [x] shift columns: no mapping needed. edge_cases and required_information are 100% determined by intent; subdesk is 100% determined by sub_category_norm; user_intent shows no version difference within any sub-category (incident excluded).
  - [x] `is_incident` (vendor text in 65, intent + date window in 5; matches the intent label 70/70). Burst scan: no other outage.
  - [x] derived from free text: `resolver` (from resolution_insights; adds detail within resolution) and `act_*` tags plus `action_primary` (from solution_steps). Both match across versions without the incident (p 0.50 / 0.11). outcome_class dropped because it duplicates resolution.
  - [ ] office or platform tags from the transcript: deferred until a finding needs them.
- [x] **Normalised dataset:** `data/conversations_normalized.jsonl` (1,000 rows, 58 columns), written by `common.write_normalized()` and loaded with `common.load_norm()`.
- [x] **Silver** (Data Processing › Silver): distributions of all 58 normalised columns in 9 groups ordered by relevance (outcome → topic → handling → LLM judgments → who/where → time → text → lineage → not relevant). 35 relevant, 23 not relevant, with reasons.
- [x] **s05 Insights › Frequency vs failure:** scatter per `sub_category_norm`. x = volume (log), y = bad-outcome rate from system facts (takeover, reopen within 7 days or thumbs down) with a 95% CI; the Slack incident is split out; a dropdown switches the metric. Candidates: vpn, printing (frequent and failing); mailbox_access, distribution_list (high takeover, likely integration).
- [x] **Focus metrics:** keep takeover and reopen as two separate lenses; drop thumbs down (sparse) and negative sentiment (unrelated). Sub-category heatmap table ranked by any (OR) count (takeover or reopen), with both columns and click-to-sort headers. Top 5: vpn, application_access, password_reset, mailbox_access, printing. A Sankey per top-5 sub-category: ticket_type → intent → outcome.
- [x] **Top 3 opportunities › 1 · VPN** (`s06_focus_vpn.py`, bordered section): 90/118 are "VPN on a Mac after an OS update". In 76% the agent gives no fix and escalates; IT applies the same documented fix every time (median 20 min). When the agent gives the steps (22), 10 employees confirm it works and none reopen. Root cause: a decision gap, not a capability gap. Intervention: self-fix first, no ticket until it fails, plus optional MDM pre-approval.
- [x] **Top 3 opportunities › 2 · Application access** (`s07_focus_appaccess.py`): 16 sparse app intents share one shape: 93% are routed to an approver, and failures happen after the hand-off. A: seat or license after approval (n=31, 61% fail), IT provisions by hand and the agent sometimes falsely promises "automatic". B: permission via owner (n=49, 35%), closed while pending, so employees come back. Intervention: auto-provision on approval, correct the "automatic" claim, never close while pending.
- [x] **Not worth acting on #1 · B takeovers** (in s07): 13 of 49 (27%); IT stands in for a silent owner, and no agent behaviour predicts it (5+ turns p = 0.02, but 0.41 without IT's own messages). The lever is an owner SLA, not the agent.
- [x] **Top 3 opportunities › 3 · Password reset** (`s08_focus_password.py`): Concur is 19% of volume but 63% of failures (31/35 fail). The agent gives the Okta reset in 35/35; IT says "separate login" in 23/23; the LLM labels 32/35 "resolved". Still happening on Aug 28. Intervention: knowledge correction plus a Concur reset; the eval checks that generic resets are unchanged.
- [x] **Not worth acting on #2 · Generic-reset takeovers** (in s08): 9 of 150; the agent's reset is right (12% fail), and IT duplicates a finished step (5/9 after the employee had already confirmed).
- [x] **Insights › Slack incident** (`s09_slack_incident.py`): Jul 20–24 burst proven to be a Slack-side vendor incident (burst p≈1e-59; added load; all 3 offices; every Slack app; IT confirms status.slack.com). Watch-out: the agent had no incident mode, naming the incident before any IT reply in only 11/70 chats (daily counts too small for a trend) and opening 51 tickets. Feeds the design doc: burst detection → broadcast answer + parent ticket.
- [~] **Superseded early plan items** (done under other names): Overview → Bronze/Silver; Unified topics → Normalization; Failure hotspots → Insights; Root cause → Top 3 opportunities; Don't act → items below. Drill-down → Sankeys in Insights. mailbox_access focus: dropped (top 3 done), mentioned in the summary instead.

## Brief coverage review (2026-11-30)

Each item maps to a section of `docs/BRIEF.md`. ✅ done · 🔧 needs a change · ❌ missing.

### 1 · Top-three opportunities (main task)
- [x] ✅ Top 3 identified and argued: VPN on Mac after OS update · application access after approval · Concur inside password_reset.
- [x] ✅ Validated against transcripts (agent, employee and IT wording), not only labels.
- [x] ✅ Root cause and intervention type per finding: decision gap → knowledge/flow · integration + flow gap · wrong knowledge.
- [x] ✅ **"Who is affected"** stated explicitly per finding (everyone, one office, one platform). It is only implicit in the robustness tables. Add a one-line "Who" KPI to each section (VPN = Mac only, all offices; Concur = all offices; app access = all).
- [x] ✅ **Robust / sensitive / "would change the ranking"**: present for VPN and Password; app access lacks a "would change the ranking" line.
- [x] ✅ **Overview tab (first tab, `s11_overview.py`)**: report flow (4 steps with icons and links) + : top 3 at a glance (size, outcome today, who, root cause, intervention, expected impact, confidence), why these 3 and not mailbox_access / printing / distribution_list, and the 2 "don't act" items.
- [x] ✅ **Method: how recurring issues were found**: how different descriptions of the same problem were grouped (v1→v2 crosswalk, sub_category_norm × user_intent, transcript rules for patterns, Concur hidden inside password_reset), and how group reliability was judged (intent agreement 100%, version parity p≈0.6, intent determinism, robustness by office/version/month). Add a precision spot-check of the keyword rules (e.g. 20 hand-read per rule).
- [x] ✅ **Label trust table** ("decide how far to trust each enrichment field, and show how"): one row per LLM field (category, sub_category, entities, resolution, sentiment, summaries) → check used → verdict (trust / use with care / don't use). Evidence exists in pieces (s02, s03, Concur 32/35 and Slack 8/70 "resolved"); consolidate it, and add resolution vs system facts as a confusion table.

### 2 · Two patterns not to act on
- [x] ✅ **Headliners** in Insights › Don't act (`s10_dont_act.py`): (1) the **Slack notifications spike**: the largest burst, but a one-off vendor outage, so no KB or integration change; its lesson (incident mode) goes to the design doc. (2) **mailbox_access + distribution_list**: 82% / 92% takeover, but the takeover is the designed manager-approval + IT step; the agent does its part (96–100%), reopen 4%. Would change our mind: large IT time per ticket → automate Exchange delegation.
- [x] ✅ Supporting notes, linked from the same tab: patterns B and C, now a supporting note (s07; finding 2 is narrowed to pattern A), generic-reset takeovers (s08).
- [x] ✅ In-report links switch tabs (`hashchange`).

### 3 · Continuous-process design (1–2 pages, Markdown)
- [x] ✅ `docs/DESIGN.md`, focused on the three hard parts and their trade-offs:
  - Detection when labels are unreliable: system-fact outcomes, transcript rules, intent-level hot spots, burst detection / incident mode, enrichment-version monitoring.
  - LLM vs human: LLM groups conversations, proposes candidates, drafts KB changes and eval sets; humans confirm the root cause and approve changes; regular label spot-checks.
  - Measuring impact: offline eval gate (recall, repeatability with 95% CI, no-bias set), then pre/post with control intents (difference-in-differences), excluding incidents and version changes, guardrails on reopen.

### 4 · Hand-in and data quality
- [x] ✅ Script plus rendered output (`EDA/output/eda_report.html`) with a sentence under each chart.
- [x] ✅ **Data issues in one place** (Overview table; Aug 8–16 dip checked: topic mix differs, takeover similar, cause unknown; kept) ("if something looks wrong, say so"): duplicates (41), version break (Jul 11), role swap (25), Slack incident, takeover inflated by IT posting after an employee had already confirmed the fix (VPN, generic reset), and the new **Aug 10–14 volume dip** (2–5 per day vs 10–19, not yet explained).
- [x] ✅ **Tools note** (`docs/TOOLS.md`): Python, pandas, plotly, scipy; Claude Code as assistant; no LLM relabelling (no API key); the eval was designed but not run.
- [x] ✅ **Continuous process and Tools tabs** (`s13_docs.py`): rendered from `docs/DESIGN.md` and `docs/TOOLS.md` at build time; loop diagram and tool strip on top.
- [x] ✅ Root `README.md`: how to run; `data/` (the brief calls it `dataset/`).

## Plot choices in s01 (alternatives to consider)

| column kind | current | alternative |
|---|---|---|
| categorical | stacked bar by version (horizontal if more than 6 values) | 100%-normalised bars per version, which compare shares across versions of different size |
| numeric | overlaid histogram (stacked bars if 15 or fewer distinct values) | box or violin by version; ECDF |
| timestamps | weekly stacked bars | daily line, which shows spikes or incidents; hour × weekday heatmap; `evaluated_at − created_at` lag |
| free text | top 15 values, stacked | length histogram; word or n-gram counts |
| entities | top 15 entities, stacked | entity co-occurrence matrix |
| transcript | messages by author role | turns-per-conversation histogram split by IT-operator presence |
