import pytest
from pydantic import ValidationError
from recept.backend import Simulator
from recept.datasets.plans import main_plans
from recept.datasets.generate import build
from recept.tools import CALL


def test_consent_correction_and_replay() -> None:
    c = build(main_plans()[0], 0)
    s = Simulator(c.initial_backend_state)
    owner = s.state.owner
    check, book = c.expected_tool_calls
    assert s.execute(owner, book, "a").status == "denied"
    assert s.execute("other", check, "").status == "denied"
    assert s.execute(owner, check, "").status == "available"
    s.authorize(owner, book, 0)
    s.correct()
    assert not s.checked
    with pytest.raises(PermissionError):
        s.authorize(owner, book, 0)
    s.authorize(owner, book, 1)
    assert s.execute(owner, book, "a").status == "denied"
    s.execute(owner, check, "")
    s.authorize(owner, book, 1)
    result = s.execute(owner, book, "a")
    assert result.receipt and s.execute(owner, book, "a") == result
    assert s.execute("other", book, "a").status == "denied"
    other = CALL.validate_python(dict(name="request_human_handoff", arguments={}))
    assert s.execute(owner, other, "a").status == "denied"
    assert len(s.state.bookings) == 1
    assert s.execute(owner, check, "").status == "busy"
    assert not c.initial_backend_state.bookings


@pytest.mark.parametrize(
    "args",
    [
        {},
        {"service": "dental", "at": "2027-01-78T27:00"},
        {"service": "vision", "at": 9},
        {"service": "skin", "at": "2027-01-09T09:00", "owner": "bad"},
    ],
)
def test_arguments(args: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        CALL.validate_python(dict(name="check_availability", arguments=args))


def test_foreign_reference() -> None:
    c = build(main_plans()[20], 0)
    s = Simulator(c.initial_backend_state)
    next(iter(s.state.bookings.values())).owner = "other"
    _, lookup, cancel = c.expected_tool_calls
    assert s.execute(s.state.owner, lookup, "").status == "unknown"
    s.authorize(s.state.owner, cancel, 0)
    assert s.execute(s.state.owner, cancel, "test").status == "denied"
    assert len(s.state.bookings) == 1


@pytest.mark.parametrize(
    "index,status",
    [
        (6, "created"),
        (7, "invalid"),
        (9, "conflict"),
        (15, "created"),
        (16, "moved"),
        (2, "cancelled"),
    ],
)
def test_recovery(index: int, status: str) -> None:
    c = build(main_plans()[index * 10], 0)
    assert c.expected_outcome == status
    if index == 15:
        assert [x.status for x in c.expected_tool_results] == [
            "available",
            "timeout",
            "created",
        ]
        assert len(c.expected_final_backend_state.receipts) == 1
    if index in (7, 9):
        assert not c.expected_final_backend_state.bookings
