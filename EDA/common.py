"""Shared loading and HTML helpers for EDA sections."""
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

import pandas as pd
import plotly.graph_objects as go

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "conversations.jsonl"


def load_raw() -> pd.DataFrame:
    """JSONL is the source of truth (entities / transcript already parsed)."""
    return pd.read_json(DATA, lines=True)


def load() -> pd.DataFrame:
    """Deduplicated: keep the latest enrichment per conversation_id."""
    df = load_raw().sort_values("evaluated_at")
    return df.drop_duplicates("conversation_id", keep="last").reset_index(drop=True)


@dataclass
class Section:
    id: str
    title: str
    lede: str = ""
    blocks: List[str] = field(default_factory=list)
    icon: str = "sparkles"  # Lucide icon name
    boxed: bool = False  # render with a border, separated from neighbouring sections

    def add(self, html: str) -> "Section":
        self.blocks.append(html)
        return self


def fig_html(fig: go.Figure, height: int = 380) -> str:
    fig.update_layout(height=height)
    return fig.to_html(full_html=False, include_plotlyjs=False, config={"displayModeBar": False, "responsive": True})


def card(title: str, body: str, note: str = "", ic: str = "sparkles") -> str:
    from icons import icon
    n = f'<p class="note">{note}</p>' if note else ""
    return f'<div class="card"><h3>{icon(ic)}<span>{title}</span></h3>{body}{n}</div>'


def grid(*cards: str) -> str:
    return '<div class="grid">' + "".join(cards) + "</div>"


def kpis(items) -> str:
    return '<div class="kpis">' + "".join(
        f'<div class="kpi"><div class="v">{v}</div><div class="l">{l}</div></div>' for l, v in items
    ) + "</div>"


def flag(html: str) -> str:
    return f'<div class="flag">{html}</div>'


def table(df: pd.DataFrame) -> str:
    return df.to_html(index=False, classes="t", border=0, escape=True)


NORM = ROOT / "data" / "conversations_normalized.jsonl"


def write_normalized() -> Path:
    """Dedupe + normalise (normalize.apply) and write data/conversations_normalized.jsonl. Source of truth from now on."""
    import normalize
    d = normalize.apply(load())
    d.to_json(NORM, orient="records", lines=True, date_format="iso", force_ascii=False)
    return NORM


def load_norm() -> pd.DataFrame:
    """Deduplicated, normalised conversations (all original columns + *_norm + derived fields)."""
    return pd.read_json(NORM, lines=True, convert_dates=["created_at", "evaluated_at"])
