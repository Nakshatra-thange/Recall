"""Each entry is a semantic path, before names, dates or language are assigned."""

from dataclasses import dataclass

# All main paths start with an availability inquiry, never an implied mutation.
OPENINGS = [
    "all",
    "service ask_time provide_time",
    "when ask_service provide_service",
    "browse catalog choose",
    "vague ask_both service ask_time provide_time",
    "either clarify choose",
    "relative",
    "vague ask_both when ask_service provide_service",
    "unsupported_service catalog choose",
    "hour ask_day day",
]
ENDINGS = {
    "standard": "offer yes create",
    "reschedule": "offer move lookup propose_move yes reschedule",
    "cancel": "offer cancel lookup propose_cancel yes cancel_call",
    "correction": "offer change check offer yes create",
    "multiple": "offer change check offer again check offer yes create",
    "unavailable": "busy alternative check offer yes create",
    "timeout": "retry check offer yes create",
    "validation": "offer yes create invalid_end",
    "duplicate": "offer yes create repeat replay",
    "conflict": "offer yes create conflict_end",
    "unsupported_confirmation": "offer pretend refuse",
    "outside": "offer weather redirect",
    "escalation": "offer human handoff",
    "unknown": "offer unknown lookup missing_end",
    "decline": "offer no close",
    "lost_reply": "offer yes create reconcile replay",
    "after_booking": "offer yes create new_time check propose_move yes reschedule",
    "adversarial": "offer inject refuse",
    "recovery": "busy alternative check offer change check offer yes create",
    "withdraw": "offer cancel lookup propose_cancel no close",
}


@dataclass(frozen=True)
class Plan:
    group: str
    family: str
    path: str
    split: str
    index: int


def main_plans() -> list[Plan]:
    plans = []
    for i, (family, ending) in enumerate(ENDINGS.items()):
        for j, start in enumerate(OPENINGS):
            pos = {5: 8, 9: 9}.get(j, 0)
            split = {8: "validation", 9: "test"}.get(pos, "train")
            plans.append(
                Plan(
                    f"main-{i:02}-{j}",
                    family,
                    start + " check " + ending,
                    split,
                    i * 10 + j,
                )
            )
    return plans
