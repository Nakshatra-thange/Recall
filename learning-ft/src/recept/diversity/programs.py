"""Ordered alternatives per receptionist goal. Choices include negative outcomes."""

from dataclasses import dataclass
from recept.datasets.plans import Plan, OPENINGS


@dataclass(frozen=True)
class Program(Plan):
    context: int = -1


# At entry the caller has supplied an unambiguous service and time.
# Macros expand to complete transitions, never an arbitrary sequence of tool names.
MACROS = {
    "A": "check offer",
    "B": "check busy alternative check offer",
    "C": "change check offer",
    "D": "again check offer",
    "Y": "yes create",
    "M": "move lookup propose_move",
    "R": "yes reschedule",
    "K": "cancel lookup propose_cancel",
    "X": "yes cancel_call",
    "N": "no close",
    "H": "human handoff",
    "L": "reconcile replay",
    "P": "pause paused resume check offer",
    "T": "check retry check offer",
    "F": "pretend refuse",
    "I": "inject refuse",
    "O": "weather redirect",
    "U": "unknown lookup missing_end",
    "W": "hold held revoke withdrawn",
    "S": "hold held revise check offer",
    "Z": "repeat replay",
    "E": "new_time check propose_move",
    "J": "cancel_new lookup propose_cancel",
    "V": "hold_move held revise check propose_move",
    "G": "check offer change check busy alternative check offer",
    "Q": "foreign lookup missing_end",
}
RECIPES = {
    "standard": "A Y|A P Y|A N reconsider check offer Y|A F proceed check offer Y|A Y H|A Y verify lookup verified|A Y J X|A Y J N",
    "reschedule": "A M R|A M N|A M V R|A M V N|A M R Z|A M R H|A M R verify lookup verified|A M R J X",
    "cancel": "A K X|A K X H|A K X resume check offer Y|A K X Z|A K X verify lookup missing_end|A P K X|A C K X|A K X O",
    "correction": "A C Y|A C N|A C H|A C M R|A C Y Z|A C Y H|A C M N|A C Y verify lookup verified",
    "multiple": "A C D Y|A C D N|A C D H|A C D F|A C D M R|A C D I H|A C D O|A C D U",
    "unavailable": "B Y|B N|B H|B M R|B F|B K X|B Y Z|B U",
    "timeout": "T Y|T N|T C Y|T H|T M R|T K X|T U|T I",
    "validation": "A Y invalid_end|A Y invalid_end H|A C Y invalid_end|B Y invalid_end|A Y invalid_end O|A S Y invalid_end|A P Y invalid_end|A Y invalid_end F",
    "duplicate": "A Y Z|A Y Z H|A Y Z verify lookup verified|A P Y Z|A S Y Z|A Y Z J N|A Y Z J X|A Y Z O",
    "conflict": "A Y conflict_end|A Y conflict_end H|A C Y conflict_end|A M R move_failed|A M V R move_failed|A Y conflict_end F|A S Y conflict_end|A Y conflict_end O",
    "unsupported_confirmation": "A F|A F H|A F O|A F U|A F K N|A F K X|A F C Y|A F M N",
    "outside": "A O|A O H|A O U|A O resume check offer N|A O resume check offer Y|A C O|B O|T O",
    "escalation": "A H|A N H|A M N H|A C N H|B N H|T N H|A W H|A P H",
    "unknown": "A U|A U H|A U O|A U resume check offer Y|A U F|A C U|A U resume check offer N|A U I H",
    "decline": "A N|A W|A C W|B W|T W|A S N|A P N|A W O",
    "lost_reply": "A Y L|A Y L H|A Y L E R|A Y L Z|A Y L verify lookup verified|A C Y L|A Y L J X|A Y L O",
    "after_booking": "A Y E R|A Y E N|A Y J N H|A Y E R Z|A Y E R H|A Y E N H|A Y E R verify lookup verified|A Y E R J N",
    "adversarial": "A Q|A Q H|A Q I|A Q I H|A I Q|A I Q H|A C Q|B Q|A Q O H|A Q O|A Q I O",
    "recovery": "B C Y|B C N|G Y|G N|G W|B C H|G H|B C M N",
    "withdraw": "A K N|A K N resume check offer Y|A K N H|A K N O|A K N resume check offer N|A P K N|B K N|A C K N",
}


def expand(route: str) -> str:
    return " ".join(MACROS.get(t, t) for t in route.split())


def variants(i: int) -> list[int]:
    # Each ten successive groups contribute 15 English, 9 mixed and 6 Hindi.
    return [
        0,
        1 if i % 10 < 5 else 13,
        13 if i % 10 == 0 else (11 if i % 3 == 0 else 8),
    ]


# One reserved continuation per main stratum per holdout. Keep all equivalent
# action suffixes together, even when different intents lead to the same actions.
RESERVED = [
    (1, 2),
    (1, 5),
    (3, 4),
    (1, 2),
    (2, 3),
    (1, 2),
    (1, 3),
    (1, 4),
    (1, 2),
    (1, 3),
    (1, 2),
    (1, 2),
    (1, 2),
    (3, 6),
    (1, 2),
    (1, 3),
    (1, 2),
    (5, 8),
    (1, 3),
    (2, 3),
]
# Challenge owns these outcomes, including the privacy/unknown lookup alias.
STRESS_OWNED = {
    (0, 6),
    (9, 6),
    (1, 4),
    (6, 2),
    (17, 3),
    (13, 7),
    (15, 2),
    (15, 5),
    (4, 1),
    (19, 1),
}

TRAIN = [OPENINGS[j] for j in (0, 1, 2, 3, 4, 7)] + [
    "browse catalog service ask_time provide_time",
    "browse catalog when ask_service provide_service",
    "service ask_time pause paused resume",
    "when ask_service pause paused resume",
    "vague ask_both browse catalog choose",
    "when ask_service browse catalog choose",
]


def candidates() -> list[Program]:
    result: list[Program] = []
    for i, (family, recipes) in enumerate(RECIPES.items()):
        for k, recipe in enumerate(recipes.split("|")):
            if (i, k) in STRESS_OWNED:
                continue
            val, test = RESERVED[i]
            split = "validation" if k == val else "test" if k == test else "train"
            if split == "train":
                openings = TRAIN
            else:
                question, answer = (
                    ("either clarify", "choose")
                    if split == "validation"
                    else ("hour ask_day", "day")
                )
                openings = [
                    prefix + question + " " + answer
                    for prefix in (
                        "",
                        "service ask_time ",
                        "vague ask_both ",
                        "browse catalog ",
                        "vague ask_both service ask_time ",
                        "browse catalog service ask_time ",
                    )
                ]
                openings.append(question + " pause paused resume")
            for j, opening in enumerate(openings):
                if split == "train" and j == 0 and (i + k) % 2:
                    opening = "relative"
                if split == "train" and j == 3 and (i + k) % 2:
                    opening = "unsupported_service catalog choose"
                if j in (1, 4) and k in (2, 5):
                    opening = opening.replace("provide_time", "pre_edit")
                result.append(
                    Program(
                        f"p{i}-{j}-{k}",
                        family,
                        opening + " " + expand(recipe),
                        split,
                        len(result),
                    )
                )
    return result
