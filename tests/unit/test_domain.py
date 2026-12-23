from datetime import date
from typing import cast

import pytest

from recall.agent.graph import route
from recall.agent.state import State, history
from recall.domain.travel import Trip, merge
from recall.providers.mock import Mock
from recall.tools.travel import Result, Search, Temporary, retryable


def test_schema() -> None:
    with pytest.raises(ValueError):
        Trip(passengers=0)
    with pytest.raises(ValueError):
        Search.model_validate({"origin": "Goa"})
    with pytest.raises(ValueError):
        Result.model_validate({"options": [{}]})
    assert (
        Trip(origin="Goa", destination="Goa").missing(date.today())[0] == "destination"
    )


def test_reducer() -> None:
    assert history(["a"] * 20, ["b"]) == ["a"] * 19 + ["b"]
    assert route(cast(State, {"event": {"route": "plan"}})) == "plan"


def test_merge() -> None:
    t = Trip(origin="Pune", budget=2000)
    d = Mock().interpret("clear budget", t, date.today())
    assert merge(t, d) == Trip(origin="Pune")
    assert (
        Mock().interpret("tomorrow", t, date(2024, 2, 28)).patch.travel_date
        == "2024-02-29"
    )


def test_retry() -> None:
    assert (
        retryable(Temporary())
        and retryable(TimeoutError())
        and not retryable(ValueError())
    )
