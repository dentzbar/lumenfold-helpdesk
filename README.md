# Lumenfold helpdesk agent: improvement analysis

Take-home exercise. Brief: [`docs/BRIEF.md`](docs/BRIEF.md). Column definitions: [`docs/DATA_DICTIONARY.md`](docs/DATA_DICTIONARY.md).

- `data/`: conversations dataset (CSV and JSONL, identical; the brief calls it `dataset/`)
- `EDA/`: analysis scripts. `EDA/build_report.py` builds `EDA/output/eda_report.html`
- `docs/`: brief, data dictionary, and the design write-up

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python EDA/build_report.py
```
