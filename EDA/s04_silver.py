"""Data Processing › Silver: distributions of the normalised dataset, columns ordered by relevance."""
from common import Section, flag, kpis, load_norm
from s01_distributions import render_groups

NOT_RELEVANT = "Not relevant / superseded"

# group -> {column: (title, kind)}; groups top-to-bottom by relevance for the analysis.
COLS = {
    "Outcome (system facts)": {
        "human_takeover": ("Human takeover", "bool"),
        "reopened_within_7d": ("Reopened within 7 days", "bool"),
        "feedback_rating": ("Feedback rating", "cat"),
        "ticket_created": ("Ticket created", "bool"),
        "turn_count": ("Turn count", "num"),
    },
    "Topic (normalised)": {
        "category_norm": ("Category (normalised)", "cat"),
        "sub_category_norm": ("Sub-category (normalised)", "cat"),
        "user_intent": ("User intent", "text"),
        "is_incident": ("Incident (derived)", "bool"),
        "ticket_type": ("Ticket type", "cat"),
    },
    "How it was handled (derived)": {
        "resolver": ("Resolver", "cat"),
        "action_primary": ("Primary action", "cat"),
        "act_escalate": ("Action: escalate", "bool"),
        "act_approval": ("Action: approval", "bool"),
        "act_vendor": ("Action: vendor", "bool"),
        "act_automation": ("Action: automation", "bool"),
        "act_verify": ("Action: verify", "bool"),
        "act_guidance": ("Action: guidance", "bool"),
        "act_collect": ("Action: collect info", "bool"),
    },
    "LLM judgments": {
        "resolution": ("Resolution (LLM)", "cat"),
        "sentiment": ("Sentiment (LLM)", "cat"),
        "interest_level": ("Interest level (LLM)", "cat"),
    },
    "Who / where": {
        "employee_site": ("Office", "cat"),
        "channel": ("Channel", "cat"),
        "employee_department": ("Department", "cat"),
        "employee_tenure_months": ("Tenure (months)", "num"),
        "employee_email": ("Employee (conversations per person)", "email"),
    },
    "Time & version": {
        "created_at": ("Conversation start (weekly)", "time"),
        "enrichment_version": ("Enrichment pipeline version", "cat"),
    },
    "Supporting text": {
        "user_request": ("User request (summary)", "text"),
        "symptom": ("Symptom", "text"),
        "feedback_text": ("Feedback text", "text"),
        "conversation_content": ("Transcript messages by author", "transcript"),
    },
    "Lineage": {
        "map_rule": ("Taxonomy mapping rule", "cat"),
        "incident_evidence": ("Incident evidence", "cat"),
    },
    NOT_RELEVANT: {
        "category": ("Category (raw)", "cat"),
        "sub_category": ("Sub-category (raw)", "cat"),
        "entities": ("Entities mentioned", "list"),
        "edge_cases": ("Edge cases", "text"),
        "required_information": ("Required information", "text"),
        "subdesk_name": ("Sub-desk", "cat"),
        "subdesk_id": ("Sub-desk ID", "cat"),
        "solution_steps": ("Solution steps", "text"),
        "resolution_insights": ("Resolution insights", "text"),
        "resolution_reasoning": ("Resolution reasoning", "text"),
        "sentiment_reasoning": ("Sentiment reasoning", "text"),
        "interest_level_reasoning": ("Interest-level reasoning", "text"),
        "desk_confidence": ("Routing confidence", "num"),
        "desk_classification_method": ("Routing method", "cat"),
        "model_id": ("Enrichment model", "cat"),
        "input_tokens": ("Enrichment input tokens", "num"),
        "output_tokens": ("Enrichment output tokens", "num"),
        "evaluated_at": ("Enrichment run time (weekly)", "time"),
        "ticket_id": ("Ticket ID", "ticket"),
        "tenant_id": ("Tenant", "const"),
        "desk_id": ("Desk ID", "const"),
        "desk_name": ("Desk", "const"),
        "conversation_id": ("Conversation ID", "id"),
    },
}

GROUP_ICON = {
    "Outcome (system facts)": "ticket", "Topic (normalised)": "folder", "How it was handled (derived)": "route",
    "LLM judgments": "brain", "Who / where": "users", "Time & version": "clock",
    "Supporting text": "messages-square", "Lineage": "git-branch", NOT_RELEVANT: "filter",
}

LEDES = {
    "Outcome (system facts)": "The outcomes we try to improve. Recorded by other systems, so the most trusted.",
    "Topic (normalised)": "What the request was about, on one taxonomy across both enrichment versions. The main segmentation axis.",
    "How it was handled (derived)": "Who resolved it and which actions were taken, derived from the transcript in normalisation.",
    "LLM judgments": "Useful but unverified LLM labels. Check against outcomes and transcripts before relying on them.",
    "Who / where": "Population cuts for checking whether a pattern is concentrated in one site, channel or team.",
    "Time & version": "Trend axis. The version break on 2026-07-11 confounds any raw LLM field over time.",
    "Supporting text": "Free text for reading examples and quoting evidence, not for counting.",
    "Lineage": "How the normalised fields were derived. Kept for traceability.",
}

NOT_RELEVANT_WHY = (
    "<b>Why these are last.</b> "
    "<code>category</code>/<code>sub_category</code>: raw taxonomies differ by version, replaced by <code>*_norm</code>. "
    "<code>entities</code>: extraction artefact that changes across versions and re-runs. "
    "<code>edge_cases</code>, <code>required_information</code>: 100% determined by <code>user_intent</code>. "
    "<code>subdesk_name</code>, <code>subdesk_id</code>: 100% determined by <code>sub_category_norm</code>. "
    "<code>solution_steps</code>, <code>resolution_insights</code>: replaced by the action tags and <code>resolver</code>. "
    "<code>*_reasoning</code>: LLM justification text for labels already above. "
    "Routing confidence/method, model, tokens, run time: pipeline metadata, not conversation behaviour. "
    "<code>ticket_id</code>, <code>conversation_id</code>: identifiers. <code>tenant_id</code>, <code>desk_id</code>, "
    "<code>desk_name</code>: constant."
)


def build():
    d = load_norm()
    covered = [c for g in COLS.values() for c in g]
    assert len(covered) == len(set(covered)), "column listed twice"
    assert set(covered) == set(d.columns), set(covered) ^ set(d.columns)

    n_bad = len(COLS[NOT_RELEVANT])
    intro = Section("silver", "Silver", icon="layers",
                    lede="Silver = the normalised file <code>data/conversations_normalized.jsonl</code>: "
                         "every column's distribution, ordered by relevance for the analysis, irrelevant ones last.")
    intro.add(kpis([("rows", f"{len(d):,}"), ("columns", len(d.columns)),
                    ("relevant", len(covered) - n_bad), ("not relevant", n_bad)]))

    groups = render_groups(d, COLS, "silver",
                           "{n:,} conversations. Colour = enrichment version: {legend}. "
                           "Hover a bar for the share within its version.", GROUP_ICON)
    for s, g in zip(groups, COLS):
        if g == NOT_RELEVANT:
            s.lede = "Kept for completeness only. Superseded, redundant, constant or pipeline metadata."
            s.blocks.insert(0, flag(NOT_RELEVANT_WHY))
        else:
            s.lede = LEDES[g] + (" " + s.lede if s.lede else "")
    return [intro] + groups
