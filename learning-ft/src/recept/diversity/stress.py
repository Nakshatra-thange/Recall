"""Separate challenge programs. No use of the main recipe table."""

from recept.diversity.programs import Program

# Five ways of resolving a corrupted or interrupted initial request.
STARTS = [
    "vague ask_both asr clarify choose",
    "noise repeat_missing service ask_time provide_time",
    "browse catalog asr clarify choose",
    "asr clarify hour ask_day day",
    "noise repeat_missing when ask_service provide_service",
]
GOALS = [
    (
        "cancel_after_change",
        "check offer change check offer yes create cancel_new lookup propose_cancel yes cancel_call",
    ),
    (
        "race_after_consent",
        "check offer hold held revise check offer yes create conflict_end",
    ),
    (
        "repeat_after_move",
        "check offer move lookup propose_move yes reschedule repeat replay",
    ),
    ("delay_then_change", "check retry check offer change check offer yes create"),
    (
        "refuse_then_transfer",
        "check offer foreign lookup missing_end inject refuse human handoff",
    ),
    (
        "lost_and_revise",
        "check offer yes create reconcile replay new_time check propose_move yes reschedule",
    ),
    ("lost_after_change", "check offer change check offer yes create reconcile replay"),
    (
        "conflicting_requests",
        "check offer change check offer again check offer no close",
    ),
    (
        "unavailable_then_claim",
        "check busy alternative check offer pretend refuse human handoff",
    ),
    (
        "cancel_reversal",
        "check offer cancel lookup propose_cancel no close resume check offer yes create",
    ),
]


def stress() -> list[Program]:
    return [
        Program(
            f"s{i}-{j}",
            family,
            start
            + " "
            + (
                end.replace("offer change check offer", "offer")
                if (i, j) == (0, 2)
                else end
            ),
            "challenge",
            1800 + i * 5 + j,
            i,
        )
        for i, (family, end) in enumerate(GOALS)
        for j, start in enumerate(STARTS)
    ]
