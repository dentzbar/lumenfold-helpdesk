# EDA

One script per step, all rendered into a single tabbed report: [`output/eda_report.html`](output/eda_report.html).

```bash
.venv/bin/python EDA/build_report.py
```

Add a step: create `sNN_<name>.py` with `build() -> Section | list[Section]`, then register it in `TABS` in `build_report.py`.

## Plan and checklist

- [x] **s00 Data checks:** CSV = JSONL (use JSONL); 41 duplicate IDs (re-enrichments, keep latest); taxonomy break at the enrichment version change on 2026-07-11.
- [x] **s01 Distributions:** every column with stats and a plot, coloured by enrichment version. Raw data only, no interpretation.
- [ ] **s02 Overview:** volume over time, channel, office, department; outcomes from ticket facts (takeover, reopen, ticket created).
- [ ] **s03 Label trust:** LLM `resolution` vs ticket facts; `sentiment` vs feedback; differences by version; hand-check about 30 transcripts.
- [ ] **s04 Unified topics:** map v1.1.0 and v2.0.0 categories to one taxonomy; cluster by request, symptom and entities; check stability across versions and with a random spot-check.
- [ ] **s05 Failure hotspots:** per topic: takeover, reopen and thumbs-down rates by office and channel; rank by size × failure rate, with CIs.
- [ ] **s06 Root cause:** read transcripts of the top candidates; classify the cause (missing or wrong knowledge, decision logic, integration, one-off incident).
- [ ] **s07 Don't act:** two patterns that look important but aren't.

## Plot choices in s01 (alternatives to consider)

| column kind | current | alternative |
|---|---|---|
| categorical | stacked bar by version (horizontal if more than 6 values) | 100%-normalised bars per version, which compare shares across versions of different size |
| numeric | overlaid histogram (stacked bars if 15 or fewer distinct values) | box or violin by version; ECDF |
| timestamps | weekly stacked bars | daily line, which shows spikes or incidents; hour × weekday heatmap; `evaluated_at − created_at` lag |
| free text | top 15 values, stacked | length histogram; word or n-gram counts |
| entities | top 15 entities, stacked | entity co-occurrence matrix |
| transcript | messages by author role | turns-per-conversation histogram split by IT-operator presence |
