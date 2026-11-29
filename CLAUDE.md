# CLAUDE.md

## Working style
- **Keep conversations precise and short. No over-explaining.**
- **Git: work directly on `main`. After every new or changed script, commit and push to `main`.** No feature branches or PRs.

## Context
- Take-home exercise for **Harmony** (AI-native ITSM in Slack/Teams, harmony.io). Brief: [docs/BRIEF.md](docs/BRIEF.md). Columns: [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md).
- Goal: the top 3 improvement opportunities for the helpdesk agent, with evidence; 2 patterns *not* worth acting on; a 1–2 page design for the continuous process. Budget is about 3–4h. Three findings argued well beat ten listed.
- Enrichment fields are LLM output and not ground truth. Validate them against `conversation_content`. Ticket facts (`human_takeover`, `reopened_within_7d`, `ticket_created`) and `feedback_*` come from other systems and are more trustworthy.

## Repo layout
- `data/`: `conversations.jsonl` (source of truth) and `conversations.csv`. The brief calls this folder `dataset/`.
- `EDA/`: analysis scripts. Each `sNN_<name>.py` exposes `build() -> Section | list[Section]`. Register each one in `TABS` in `EDA/build_report.py`. The plan and checklist live in [EDA/README.md](EDA/README.md); tick items off as they are done.
- `EDA/output/eda_report.html`: the **single** self-contained HTML report (Plotly inlined). Rebuild with `.venv/bin/python EDA/build_report.py`.
- `EDA/theme.py`: Harmony theme (Plotly template and CSS). `EDA/common.py`: loading (`load()` dedupes) and HTML helpers (`card`, `grid`, `kpis`, `flag`, `table`, `fig_html`).
- Env: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt` (Python 3.9).

## Report style (Harmony brand, from harmony.io CSS)
- Primary violet `#6560fd`, navy text/header `#191c28`, plum `#2f2935`, lime accent `#cfff5e`, page tint `#f3f3ff`, muted `#d7e0f8`, slate secondary text `#66688f`.
- Font: Poppins. Harmony's heading font, Almarena, is not on Google Fonts, so Poppins is used for headings too.
- Outcome colors are fixed in `theme.OUTCOME`. Use them everywhere.
- Every chart or table gets one sentence of interpretation (`note=`).

## Verified data facts
- CSV and JSONL are **identical**: 1,041 rows, 44 columns, same order and values. The only differences are type parsing (timestamps, float rounding). **Use the JSONL.**
- **41 duplicate `conversation_id`s**, giving 1,000 unique conversations. They are re-enrichments: only `evaluated_at` and `entities` differ. Keep the latest (`common.load()`).
- **Enrichment version break on 2026-07-11**: v1.1.0 (Claude 3.5 Haiku) covers Jun 1–Jul 10 and v2.0.0 (Claude Sonnet 4.5) covers Jul 11–Aug 29. The `category` taxonomies barely overlap (e.g. Account & Login → Identity & Authentication, Connectivity → Network & VPN, Software → Software & Licensing, Hardware → Hardware & Peripherals, Access Request → Application Access). Category trends over time are confounded until both are mapped to one taxonomy. Version may also shift `resolution`, `sentiment` and other fields.
- **Normalisation:** `EDA/normalize.py` `apply(df)` adds `category_norm`, `sub_category_norm` and `map_rule` (v1 mapped to the v2 taxonomy, plus the v2 fix that sends "Express frustration" to complaint). Always analyse topics with `*_norm`. It also adds `is_incident`, `incident_evidence`, `resolver` (who resolved it), `act_*` action tags and `action_primary`. Don't compare raw `entities` across versions; it's an extraction artefact.
- **Slack-notifications incident:** Jul 20–24, 70 conversations (`user_intent == "Receive Slack notifications"`). It's real and confirmed in the transcripts. It is a one-off burst, so treat it separately in trend and bias work.
- Window: 2026-06-01 to 2026-08-29. Channels: slack 812, portal 178, teams 51. Sites: Austin, Berlin, Tel Aviv.
- Raw rates (before dedup): human_takeover 37%, reopened_7d 8%, ticket_created 71%. Feedback on 11% of rows (64 down, 50 up).
