# Where should the helpdesk agent improve?

Take-home analysis of 90 days of Lumenfold helpdesk conversations (1,041 rows, 1,000 unique conversations).

## Start here

1. **Report:** open [`EDA/output/eda_report.html`](EDA/output/eda_report.html) in a browser. Start at the Overview tab.
   GitHub does not render it, so download or clone first. Fonts need internet; everything else is embedded.
2. **Continuous process design:** [`docs/DESIGN.md`](docs/DESIGN.md)
3. **Tools note:** [`docs/TOOLS.md`](docs/TOOLS.md)

## Findings

| # | Opportunity | Today | Root cause | Intervention | Expected, same 90 days | Confidence |
|---|---|---|---|---|---|---|
| 1 | VPN on a Mac after an OS update | 69 of 90 taken over | the agent knows the fix but gives it in 24% of chats | make the self-fix the first answer | 69 → 28–53 takeovers | robust; fix success rests on 22 chats |
| 2 | Application access after approval | 47 of 120 fail | seats are assigned by hand (pattern A); some chats sign off while pending (pattern B) | assign on approval; keep pending requests open | 47 → 27–34 failures | mixed: A solid, B weak |
| 3 | Concur login | 31 of 35 fail | the agent resets Okta; Concur has its own login | correct the knowledge, add a Concur reset | 31 → 14–19 failures | cause robust, impact uncertain |

**Looks important, but we would not act:** the Slack notifications spike (one-off vendor outage), and mailbox access and
distribution lists (82% and 92% takeover, mostly the designed approval or IT step).

Expected ranges are estimates, not measured effects.

## Reproduce

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python EDA/build_report.py
```

This rebuilds `data/conversations_normalized.jsonl` and the report.

## Layout

- `data/`: the raw files (the brief calls this folder `dataset/`) and the normalised dataset
- `EDA/`: one script per section; plan and brief coverage in [`EDA/README.md`](EDA/README.md)
- `docs/`: brief, data dictionary, design, tools note
