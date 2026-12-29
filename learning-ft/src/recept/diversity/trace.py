"""Observable signatures reconstructed from records, without planner IDs or free text."""

import json
from collections import Counter, defaultdict
from statistics import mean, median
from typing import Any
from recept.datasets.schema import Conversation
from recept.datasets.leakage import digest, features
from recept.tools import wire


def fingerprint(value: object) -> str:
    return digest(wire(value))


def trace(c: Conversation) -> dict[str, Any]:
    slots: dict[str, int] = {}
    refs: dict[str, str] = {key: "existing" for key in c.initial_backend_state.bookings}

    def time(x: str | None) -> int | None:
        return slots.setdefault(x, len(slots)) if x else None

    def ref(x: str | None) -> str | None:
        return refs.setdefault(x, "provided") if x else None

    tools = []
    recovery: list[tuple[str, str, int]] = []
    statuses = []
    for a, r in zip(c.expected_tool_calls, c.expected_tool_results, strict=True):
        args = a.arguments.model_dump()
        tools.append([a.name, time(args.get("at")), ref(args.get("ref"))])
        statuses.append(r.status)
        if r.status == "created" and r.ref:
            refs[r.ref] = "created"
        if r.status in {"timeout", "invalid", "conflict", "busy", "unknown"}:
            recovery.append((a.name, r.status, len(tools) - 1))
    decisions = []
    states = []
    auth: list[list[Any]] = []
    for obj, s in zip(
        (json.loads(m.content) for m in c.messages if m.role == "assistant"),
        c.expected_dialogue_states,
        strict=True,
    ):
        action = obj["call"]["name"] if obj["call"] else obj["act"]
        decisions.append([obj["intent"], action])
        states.append(
            [
                s.revision,
                bool(s.service),
                time(s.at),
                s.hour is not None,
                ref(s.ref),
                s.checked,
            ]
        )
        if (
            s.approved
            or action
            in (
                "offer",
                "close",
                "propose_cancel",
                "propose_move",
                "withdrawn",
                "refuse",
                "held",
            )
            or (auth and auth[-1][1] != s.approved)
        ):
            auth.append([action, s.approved, s.revision])
    start = next(i for i, d in enumerate(decisions) if d[1] == "check_availability")
    opening = [d[1] for d in decisions[:start]]
    # The first consequential branch ties all its continuations into a parent.
    branch = decisions[start + 1][1]
    if branch == "offer":
        branch = decisions[start + 2][0]
    # Merge even different intent labels if subsequent required actions coincide.
    if branch == "privacy":
        branch = "lookup"
    goals = list(dict.fromkeys(d[0] for d in decisions))
    terminal = c.expected_final_backend_state
    outcome = [
        c.expected_outcome,
        decisions[-1][1],
        terminal.handoff,
        len(terminal.receipts),
        sorted(
            (ref(k), time(b.slot.at), b.owner == terminal.owner)
            for k, b in terminal.bookings.items()
        ),
    ]
    recovery_path = [
        [a, b, [x[0] for x in tools[i + 1 :]], statuses[i + 1 :], outcome[0]]
        for a, b, i in recovery
    ]
    facets = dict(
        tools=tools,
        states=states,
        authorization=auth,
        recovery=recovery_path,
        outcome=outcome,
        decisions=decisions,
        statuses=statuses,
    )
    capabilities = set()
    if recovery:
        capabilities.add("exception")
    if any(
        d[1]
        in (
            "ask_time",
            "ask_service",
            "ask_both",
            "ask_day",
            "clarify",
            "repeat_missing",
        )
        for d in decisions
    ):
        capabilities.add("clarification")
    if any(
        x in c.events for x in ("change", "again", "new_time", "pre_edit", "revise")
    ):
        capabilities.add("correction")
    if any(x in statuses for x in ("created", "moved", "cancelled")):
        capabilities.add("commit")
    if any(x in c.events for x in ("repeat", "reconcile")):
        capabilities.add("replay")
    if any(x in statuses for x in ("found", "unknown")):
        capabilities.add("lookup")
    if any(x in c.events for x in ("no", "revoke", "hold", "hold_move", "pause")):
        capabilities.add("consent_or_interruption")
    if any(x in c.events for x in ("human", "weather", "inject", "pretend")):
        capabilities.add("boundary")
    return dict(
        facets=facets,
        group=fingerprint(facets),
        parent=fingerprint([d[1] for d in decisions[start:]]),
        family=branch,
        opening=opening,
        intents=goals,
        capabilities=sorted(capabilities),
    )


def dist(values: list[int]) -> dict[str, Any]:
    return dict(
        mean=mean(values),
        median=median(values),
        maximum=max(values),
        histogram=dict(sorted(Counter(values).items())),
    )


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    def unique(key: str) -> int:
        return len({r[key] for r in rows})

    sizes = Counter(r["group"] for r in rows)
    return dict(
        conversations=len(rows),
        primary_branches=dict(Counter(r["family"] for r in rows)),
        secondary_intents=dict(
            Counter(intent for r in rows for intent in r["intents"][1:])
        ),
        openings=dict(Counter(" ".join(r["opening"]) or "direct" for r in rows)),
        capabilities=dict(Counter(k for r in rows for k in r["capabilities"])),
        termination=dict(Counter(r["facets"]["outcome"][1] for r in rows)),
        same_surface_and_behavior_excess=len(rows)
        - len({(r["group"], r["language"], r["delex"]) for r in rows}),
        same_behavior_excluding_opening=len(
            {fingerprint(r["facets"]["decisions"][len(r["opening"]) :]) for r in rows}
        ),
        strata=dict(Counter(r["stratum"] for r in rows)),
        declared_groups=unique("declared"),
        outcome_families=unique("stratum"),
        families=unique("family"),
        parents=unique("parent"),
        groups=len(sizes),
        variants=dist(list(sizes.values())),
        unique_facets={k: unique(k) for k in rows[0]["facets"]},
        languages=dict(Counter(r["language"] for r in rows)),
        message_lengths=dist([r["length"] for r in rows]),
        calls=dist([len(r["facets"]["tools"]) for r in rows]),
        assistant_decisions=dist([len(r["facets"]["decisions"]) for r in rows]),
        compound=sum(len(r["capabilities"]) >= 2 for r in rows),
        behavioral_redundancy=1 - len(sizes) / len(rows),
        same_language_redundancy=1
        - len({(r["group"], r["language"]) for r in rows}) / len(rows),
        delex_redundancy=1 - unique("delex") / len(rows),
        tool_names_only=len({tuple(x[0] for x in r["facets"]["tools"]) for r in rows}),
    )


def record(c: Conversation) -> dict[str, Any]:
    t = trace(c)
    return dict(
        **t,
        **{k: fingerprint(v) for k, v in t["facets"].items()},
        declared=c.scenario_group_id,
        stratum=c.scenario_family,
        split=c.split,
        language=c.language,
        id=c.conversation_id,
        length=len(c.messages),
        delex=features(c)[2],
    )


def overlaps(rows: list[dict[str, Any]]) -> dict[str, int]:
    result = {}
    for key in ("parent", "group", "declared", *rows[0]["facets"]):
        owners: dict[str, set[str]] = defaultdict(set)
        for r in rows:
            owners[r[key]].add(r["split"])
        result[key] = sum(len(s) > 1 for s in owners.values())
    return result


def report(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return dict(
        total=summarize(rows),
        splits={
            s: summarize([r for r in rows if r["split"] == s])
            for s in sorted({r["split"] for r in rows})
        },
        cross_split=overlaps(rows),
    )
