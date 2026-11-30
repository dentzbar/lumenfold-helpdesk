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
- [x] **Focused analysis › 1 · VPN** (`s06_focus_vpn.py`, bordered section): 90/118 are "VPN on a Mac after an OS update". In 76% the agent gives no fix and escalates; IT applies the same documented fix every time (median 20 min). When the agent gives the steps (22), 10 employees confirm it works and none reopen. Root cause: a decision gap, not a capability gap. Intervention: self-fix first, no ticket until it fails, plus optional MDM pre-approval.
- [x] **Focused analysis › 2 · Application access** (`s07_focus_appaccess.py`): 16 sparse app intents share one shape: 93% are routed to an approver, and failures happen after the hand-off. A: seat or license after approval (n=31, 61% fail), IT provisions by hand and the agent sometimes falsely promises "automatic". B: permission via owner (n=49, 35%), closed while pending, so employees come back. Intervention: auto-provision on approval, correct the "automatic" claim, never close while pending.
- [x] **Not worth acting on #1 · B takeovers** (in s07): 13 of 49 (27%); IT stands in for a silent owner, and no agent behaviour predicts it (all p > 0.5). The lever is an owner SLA, not the agent.
- [x] **Focused analysis › 3 · Password reset** (`s08_focus_password.py`): Concur is 19% of volume but 63% of failures (31/35 fail). The agent gives the Okta reset in 35/35; IT says "separate login" in 23/23; the LLM labels 32/35 "resolved". Still happening on Aug 28. Intervention: knowledge correction plus a Concur reset; the eval checks that generic resets are unchanged.
- [x] **Not worth acting on #2 · Generic-reset takeovers** (in s08): 9 of 150; the agent's reset is right (12% fail), and IT duplicates a finished step (5/9 after the employee had already confirmed).
- [x] **Insights › Slack incident** (`s09_slack_incident.py`): Jul 20–24 burst proven to be a Slack-side vendor incident (burst p≈1e-59; added load; all 3 offices; every Slack app; IT confirms status.slack.com). Watch-out: the agent had no incident mode, naming the incident in only 15/70 chats (no learning across the 5 days) and opening 51 tickets. Feeds the design doc: burst detection → broadcast answer + parent ticket.
- [ ] **Focused analysis › 4:** mailbox_access.
- [ ] **Drill-down:** category → sub_category → intent (Sankey + table) for the top-right candidates.
- [ ] **s04 Overview:** volume over time, channel, office, department; outcomes from ticket facts (takeover, reopen, ticket created).
- [ ] **s05 Label trust:** LLM `resolution` vs ticket facts; `sentiment` vs feedback; differences by version; hand-check about 30 transcripts.
- [ ] **s06 Unified topics:** map v1.1.0 and v2.0.0 categories to one taxonomy; cluster by request, symptom and entities; check stability across versions and with a random spot-check.
- [ ] **s07 Failure hotspots:** per topic: takeover, reopen and thumbs-down rates by office and channel; rank by size × failure rate, with CIs.
- [ ] **s08 Root cause:** read transcripts of the top candidates; classify the cause (missing or wrong knowledge, decision logic, integration, one-off incident).
- [ ] **s09 Don't act:** two patterns that look important but aren't.

## Investigation directions (later)

- [ ] What happened in the week of Jul 20?
- [ ] What happened in the week of Aug 10?

## Plot choices in s01 (alternatives to consider)

| column kind | current | alternative |
|---|---|---|
| categorical | stacked bar by version (horizontal if more than 6 values) | 100%-normalised bars per version, which compare shares across versions of different size |
| numeric | overlaid histogram (stacked bars if 15 or fewer distinct values) | box or violin by version; ECDF |
| timestamps | weekly stacked bars | daily line, which shows spikes or incidents; hour × weekday heatmap; `evaluated_at − created_at` lag |
| free text | top 15 values, stacked | length histogram; word or n-gram counts |
| entities | top 15 entities, stacked | entity co-occurrence matrix |
| transcript | messages by author role | turns-per-conversation histogram split by IT-operator presence |
