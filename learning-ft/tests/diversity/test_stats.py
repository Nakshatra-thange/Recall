from dataclasses import replace
import pytest
from recept.diversity.statistics import (
    Observation,
    aggregate,
    bootstrap,
    synthetic,
    sensitivity,
)


def rows() -> list[Observation]:
    return [
        Observation(
            str(i),
            "a" if i < 3 else "b",
            "parent",
            "family",
            "en" if i < 3 else "hi",
            float(i == 3),
        )
        for i in range(4)
    ]


def test_unequal_clusters_and_hierarchy() -> None:
    a = rows()
    assert aggregate(a) == dict(
        micro=0.25, group=0.5, parent=0.25, family=0.25, language={"en": 0.0, "hi": 1.0}
    )
    assert bootstrap(a, cluster="group", estimand="macro")["estimate"] == 0.5
    assert bootstrap(a, cluster="group")["estimate"] == 0.25
    one = bootstrap(a)
    assert (
        one["units"] == 1 and one["small_cluster_warning"] and one["interval"] is None
    )
    # Replicate the full cluster at identical weights and recover identical draws.
    twice = a + [replace(x, conversation="copy" + x.conversation) for x in a]
    assert bootstrap(a, cluster="group") == bootstrap(twice, cluster="group")


def test_pairing_and_determinism() -> None:
    a = rows()
    b = [replace(x, value=x.value + 0.125) for x in reversed(a)]
    assert aggregate(b, a)["micro"] == 0.125
    assert bootstrap(b, a, cluster="group")["interval"] == [0.125, 0.125]
    assert bootstrap(a, a[::-1], cluster="group")["interval"] == [0.0, 0.0]
    assert bootstrap(b, a, cluster="group", seed=73) == bootstrap(
        b[::-1], a[::-1], cluster="group", seed=73
    )
    with pytest.raises(ValueError):
        bootstrap(a, b[1:])
    with pytest.raises(ValueError):
        bootstrap(a, a[:-1] + [replace(a[-1], language="hi2")])
    with pytest.raises(ValueError):
        bootstrap(a + a)
    with pytest.raises(ValueError):
        bootstrap([])
    with pytest.raises(ValueError):
        bootstrap(a, repetitions=1)
    with pytest.raises(ValueError):
        bootstrap([replace(a[0], value=float("nan"))])
    with pytest.raises(ValueError):
        aggregate(a + [replace(a[0], conversation="extra", family="unrelated")])


def test_controls() -> None:
    results = synthetic()
    assert results == synthetic()
    assert results["perfect"]["parent_micro"]["degenerate"]
    assert (
        results["perfect"]["group_micro"]["interval"][0]
        < results["independent"]["group_micro"]["interval"][0]
    )
    assert results["partial"]["group_micro"]["repetitions"] == 10000
    assert results["concentrated"]["group_micro"]["interval"][0] == 0.0
    assert (
        results["unequal"]["averages"]["micro"]
        < results["unequal"]["averages"]["group"]
        == 0.5
    )
    for name, delta in [("identical", 0.0), ("constant_gain", 0.25)]:
        for kind in ("group_micro", "parent_micro", "group_macro"):
            assert results[name][kind]["interval"] == [delta, delta]


def test_ess() -> None:
    assert sensitivity([15] * 20)["rho"]["0.50"]["equal"] == 37.5
    assert sensitivity([3] * 100)["rho"]["0.50"]["equal"] == 150
    assert sensitivity([1, 3])["rho"]["1.00"]["unequal"] == 1.6
    assert sensitivity([1, 3])["rho"]["0.00"]["unequal"] == 4
    with pytest.raises(ValueError):
        sensitivity([])
