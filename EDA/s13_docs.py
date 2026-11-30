"""Continuous process and Tools tabs. The text is rendered from docs/*.md at build time; only the visuals live here."""
import re
from types import SimpleNamespace

import markdown

from common import ROOT, Section, card, grid

# step, emoji, who does it, hard part (1 detect & validate, 2 LLM vs human, 3 measure)
LOOP = [("Detect", "🔎", ("rule", "LLM"), 1), ("Validate", "✅", ("rule", "human"), 1),
        ("Diagnose", "🧭", ("LLM", "human"), 2), ("Fix", "🛠️", ("LLM", "human"), 2),
        ("Evaluate", "🧪", ("rule", "LLM"), 3), ("Ship gradually", "🚀", ("human",), 3),
        ("Measure", "📏", ("rule",), 3), ("Keep or roll back", "🔁", ("LLM", "human"), 3)]
WHO = {"rule": "⚙️ rule", "LLM": "🤖 LLM", "human": "👤 human"}


def _md(text: str) -> str:
    html = markdown.markdown(text, extensions=["tables"])
    html = re.sub(r"<(/?)h3>", r"<\1h4>", html).replace("<table>", "<table class='t'>")
    return f"<div class='md'>{html}</div>"


def _split(name: str):
    """(intro, {heading: body}) of a docs/*.md file, split on '## ' headings."""
    parts = re.split(r"^## +(.+)$", (ROOT / "docs" / name).read_text(encoding="utf-8"), flags=re.M)
    intro = re.sub(r"^# .+\n", "", parts[0]).strip()
    return intro, dict(zip([h.strip() for h in parts[1::2]], [b.strip() for b in parts[2::2]]))


def _loop(part: int) -> str:
    steps = "".join(
        f"<li class='{'on' if p == part or part == 2 else ''}'><span class='lp-e'>{e}</span><b>{n}</b>"
        + "".join(f"<span class='lp-w {w}'>{WHO[w]}</span>" for w in who) + "</li>" for n, e, who, p in LOOP)
    return f"<ol class='loop'>{steps}</ol>"


def _design(k: int, icon: str, note: str):
    def build():
        intro, secs = _split("DESIGN.md")
        assert len(secs) == 3, f"DESIGN.md must keep its three '## ' parts, found {list(secs)}"
        title, body = list(secs.items())[k - 1]
        s = Section(f"design-{k}", re.sub(r"^\d+\.\s*", "", title), icon=icon, boxed=True)
        s.add(grid(card("The loop", _loop(k), note, ic="refresh-cw")))
        s.add(grid(card("Design", (_md(intro) if k == 1 else "") + _md(body), "Rendered from docs/DESIGN.md.",
                        ic="file-text")))
        return [s]
    return SimpleNamespace(build=build)


detect = _design(1, "search", "Highlighted: the steps that find a candidate and decide whether it is real.")
review = _design(2, "users", "Who does what at every step. Anything that changes the agent's answers needs a human.")
measure = _design(3, "ruler", "Highlighted: the steps that show whether a change worked, and what happens next.")


def _tools():
    chips = [("🐍", "Python 3.9", "pandas · numpy"), ("📐", "scipy", "statistical tests"), ("📊", "Plotly", "charts"),
             ("🖥️", "Headless Chrome", "page checks"), ("🤖", "Claude Code", "code, drafts, sample reading")]
    cols = [("🤖", "Claude Code did", ["Most code, the report and first drafts", "Read the transcript samples (one non-blind reader)"]),
            ("👤", "The author did", ["Set the questions, metric and focus", "Shaped the interventions and challenged results"]),
            ("🚫", "Not done", ["No LLM labels added to the data", "Evaluations designed, not run", "No blind human review of the samples"])]
    strip = "".join(f"<div class='tl'><span>{e}</span><b>{n}</b><small>{d}</small></div>" for e, n, d in chips)
    three = "".join(f"<div class='tl-col'><h4>{e} {t}</h4><ul>" + "".join(f"<li>{x}</li>" for x in xs) + "</ul></div>"
                    for e, t, xs in cols)
    intro, secs = _split("TOOLS.md")
    full = intro + "".join(f"\n\n### {h}\n\n{b}" for h, b in secs.items())
    s = Section("tools", "Tools, and how the LLM assistant was used", icon="wrench", boxed=True)
    s.add(f"<div class='tl-strip'>{strip}</div><div class='tl-cols'>{three}</div>")
    s.add(grid(card("Full note", _md(full), "Rendered from docs/TOOLS.md.", ic="file-text")))
    return [s]


tools = SimpleNamespace(build=_tools)
