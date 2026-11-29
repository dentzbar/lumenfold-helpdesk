"""Inline SVG icons (Lucide, ISC licence, vendored in assets/icons) and Harmony brand assets."""
import base64
import re
from functools import lru_cache
from pathlib import Path

ASSETS = Path(__file__).parent / "assets"

# Column -> Lucide icon name.
COLUMN = {
    "conversation_id": "hash", "tenant_id": "building-2", "created_at": "calendar",
    "evaluated_at": "calendar-clock", "enrichment_version": "git-branch", "model_id": "cpu",
    "input_tokens": "arrow-down-to-line", "output_tokens": "arrow-up-from-line", "channel": "message-square",
    "category": "folder", "sub_category": "folder-tree", "ticket_type": "tag",
    "user_request": "message-circle-question", "user_intent": "target", "entities": "boxes",
    "symptom": "stethoscope", "edge_cases": "triangle-alert", "required_information": "clipboard-list",
    "desk_id": "fingerprint", "desk_name": "headset", "subdesk_id": "fingerprint", "subdesk_name": "layers",
    "desk_confidence": "gauge", "desk_classification_method": "route",
    "resolution": "circle-check-big", "resolution_reasoning": "brain", "resolution_insights": "lightbulb",
    "solution_steps": "list-ordered", "sentiment": "smile", "sentiment_reasoning": "brain",
    "interest_level": "flame", "interest_level_reasoning": "brain", "turn_count": "repeat",
    "ticket_created": "ticket", "ticket_id": "hash", "human_takeover": "user-check",
    "reopened_within_7d": "rotate-ccw", "feedback_rating": "thumbs-up", "feedback_text": "message-square-text",
    "employee_email": "mail", "employee_site": "map-pin", "employee_department": "briefcase",
    "employee_tenure_months": "hourglass", "conversation_content": "messages-square",
    "category_norm": "folder", "sub_category_norm": "folder-tree", "resolver": "user-check",
    "action_primary": "list-ordered", "is_incident": "flame", "has_it_operator": "headset",
    "act_vendor": "building-2", "act_escalate": "triangle-alert", "act_approval": "shield-check",
    "act_automation": "wand-sparkles", "act_verify": "search", "act_guidance": "lightbulb",
    "act_collect": "clipboard-list", "map_rule": "route", "incident_evidence": "scale",
}


@lru_cache(maxsize=None)
def _raw(name: str) -> str:
    svg = (ASSETS / "icons" / f"{name}.svg").read_text()
    svg = re.sub(r"<!--.*?-->", "", svg, flags=re.S).strip()
    return _strip_root(svg)


def _strip_root(svg: str) -> str:
    """Drop class/width/height from the root <svg> tag only (child <rect>s need theirs)."""
    head, rest = svg.split(">", 1)
    return re.sub(r'\s(class|width|height)="[^"]*"', "", head) + ">" + rest


def icon(name: str, cls: str = "ic") -> str:
    return _raw(name).replace("<svg", f'<svg class="{cls}" aria-hidden="true"', 1)


def logo() -> str:
    svg = (ASSETS / "harmony_logo.svg").read_text()
    return _strip_root(svg).replace("<svg", '<svg class="logo"', 1)


def favicon() -> str:
    return "data:image/png;base64," + base64.b64encode((ASSETS / "harmony_icon.png").read_bytes()).decode()
