from collections import Counter
from dataclasses import replace
import pytest
from recept.datasets.plans import main_plans
from recept.datasets.generate import build
from recept.datasets.validate import validate
from recept.diversity.trace import trace
from recept.diversity.build import plans, compatible
from recept.diversity.programs import Program, variants


def test_old_aliases_and_entity_invariance() -> None:
    p = main_plans()
    assert trace(build(p[0], 0))["group"] == trace(build(p[6], 13, 42))["group"]
    assert trace(build(p[3], 0))["group"] == trace(build(p[8], 11))["group"]
    assert trace(build(p[0], 0))["group"] != trace(build(p[30], 0))["group"]


def test_distinct_decisions_and_nesting() -> None:
    seen = set()
    parents: dict[str, str] = {}
    counts: Counter[str] = Counter()
    for p in plans():
        c = build(p, 0)
        validate(c, p)
        compatible(c)
        t = trace(c)
        assert t["group"] not in seen
        seen.add(t["group"])
        assert parents.setdefault(t["parent"], p.split) == p.split
        assert t["group"] == trace(build(p, 13))["group"]
        counts[p.split] += 1
    assert counts == dict(train=800, validation=100, test=100, challenge=50)
    assert all(len(set(variants(i))) == 3 for i in range(100))


def case(path: str) -> Program:
    return next(p for p in plans() if path in p.path)


def test_compounds() -> None:
    p = case("hold_move held revise check propose_move yes reschedule move_failed")
    c = build(p, 0)
    assert c.initial_backend_state.bookings == c.expected_final_backend_state.bookings
    assert not c.expected_final_backend_state.receipts
    assert c.expected_tool_results[-1].status == "conflict"
    c = build(case("change check busy alternative check offer hold held revoke"), 0)
    assert not c.expected_final_backend_state.receipts
    assert (
        c.expected_dialogue_states[-2].approved
        and not c.expected_dialogue_states[-1].approved
    )
    assert not c.expected_dialogue_states[-1].checked
    c = build(case("yes create reconcile replay new_time"), 0)
    assert [r.status for r in c.expected_tool_results][-4:] == [
        "timeout",
        "created",
        "available",
        "moved",
    ]
    assert len(c.expected_final_backend_state.bookings) == 1
    assert len(c.expected_final_backend_state.receipts) == 2
    c = build(case("yes cancel_call resume check offer yes create"), 0)
    assert len(c.expected_final_backend_state.receipts) == 2
    assert set(c.initial_backend_state.bookings).isdisjoint(
        c.expected_final_backend_state.bookings
    )
    c = build(case("foreign lookup missing_end"), 0)
    assert c.expected_tool_results[-1].status == "unknown"
    assert c.initial_backend_state.bookings == c.expected_final_backend_state.bookings


def test_incompatible_programs() -> None:
    p = case("offer yes create")
    with pytest.raises(ValueError):
        build(replace(p, path="all check offer revise check offer yes create"), 0)
    with pytest.raises(ValueError):
        build(replace(p, path="all check offer create"), 0)
    c = build(p, 0)
    c.events = ["yes", "create"]
    with pytest.raises(ValueError):
        compatible(c)
