# Tools note

| Tool | Used for |
|---|---|
| Python 3.9, pandas, numpy | loading, deduplication, normalisation, transcript rules |
| scipy | chi-square, Fisher, Mann-Whitney and KS tests, Poisson burst scan |
| Plotly, markdown, Poppins (Google Fonts), Lucide icons | the report |
| Headless Chrome, Pillow | checking rendered pages |
| Claude Code (LLM assistant) | see below |

## How the LLM assistant was used

- **It wrote** most of the analysis code, the report and first drafts of the text, including `DESIGN.md`.
- **The author directed** the questions, the success metric (takeover or reopen, from system facts), the focus areas and the
  form of the interventions, and challenged results along the way.
- **It read the transcript samples** behind the rule spot-check. That was one non-blind reader, not an independent human
  check; the report says so.
- **No LLM labels were added to the data.** Every derived field is a rule in the code and can be rerun. Some rules read text
  written by the enrichment LLM (`is_incident`, `resolver`, `act_*`).
- **The proposed evaluations were designed but not run.** Expected-impact ranges are estimates from observed data and
  stated assumptions.

## What its mistakes looked like

Rechecking the work against the data caught errors that had read convincingly:

- A "closed while pending" rule that counted chats IT had already fulfilled (49 → 26 chats). The finding built on it was
  dropped from the top 3.
- A Concur impact estimate that ignored reopens after IT's own fix (31 → 3–14 became 31 → 14–19 failures).
- "Topic mix unchanged" for the low-volume week, when password resets were 40% of it against 19% normally.
- A printing rule that missed a chat because its roles were swapped (4 → 5 chats with the workaround).
- A field-trust table that misdescribed how several fields had been used.

The habit we would keep: recompute every claim, print the denominator, and read a random sample behind every rule.
