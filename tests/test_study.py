import hashlib
import json
from pathlib import Path

import pytest

from eval.report import distribution, load, mcnemar, paired, retrieval
from eval.study import citation, score


def test_dataset_frozen() -> None:
    path = Path("eval/research-v1.jsonl")
    assert (
        hashlib.sha256(path.read_bytes()).hexdigest()
        == "9fe34980fbedc2840e3bafdaacc6adaa84082883a38086f76ca256daf02a2ed6"
    )
    cases = load(path)
    assert len({c["persona_id"] for c in cases}) == len(cases) == 44
    assert sum(x["split"] == "heldout" for x in cases) == 36
    for x in cases:
        g = x["gold"]
        assert set(g["relevant"]).isdisjoint(g["forbidden"])
        assert set(g["relevant"] + g["forbidden"]) == {v["id"] for v in x["sessions"]}
        assert all(
            v["owner"] == x["persona_id"] and not v["expired"]
            for v in x["sessions"]
            if v["id"] in g["relevant"]
        )


def test_metrics() -> None:
    assert retrieval([]) == distribution([]) == {"n": 0}
    r = retrieval([1, 3, 0])
    assert (r["P1"], r["P3"], r["R5"], r["MRR"]) == (0.3333, 0.2222, 0.6667, 0.4444)
    assert mcnemar(0, 0) == 1
    assert mcnemar(5, 0) == 0.0625
    assert distribution([3, 1, 2])["p95"] == 3


def test_cluster() -> None:
    rows = [
        {"case": case, "arm": a, "ok": a == "D" and case == "x"}
        for case in "xxxy"
        for a in "BD"
    ]
    assert paired(rows, "B", "ok") == {"n": 2, "delta": 0.5, "interval": [0.0, 1.0]}


@pytest.mark.parametrize("bad", [True, "1", 1.0, None, []])
def test_citation(bad: object) -> None:
    with pytest.raises(ValueError):
        citation(json.dumps({"source": bad}))
    assert citation('{"source":0}') == "0"


def test_deadline_and_forbidden() -> None:
    case = load(Path("eval/research-v1.jsonl"))[0]
    row = {
        "choice": "1",
        "value": "aisle",
        "trip": {},
        "args": {},
        "tool": "",
        "status": "answer",
        "total": 20001,
        "ids": ["1", "2"],
        "foreign": False,
        "effects": 0,
        "ops": [],
    }
    score(case, row)
    assert row.get("failure") == "deadline" and not row["ok"]
    row.update(total=1, choice="2")
    score(case, row)
    assert row.get("failure") == "irrelevant"
    row.update(choice="3")
    score(case, row)
    assert row.get("failure") == "unsupported"


def test_archived_runs() -> None:
    root = Path("eval/runs")
    gold = {x["case_id"]: x for x in load(Path("eval/research-v1.jsonl"))}
    from eval.report import summarize

    reports = json.loads((root / "summary.json").read_text())
    for name in ("E1", "apple", "E3", "E4", "E5", "speechless"):
        path = root / name
        cfg = json.loads((path / "config.json").read_text())
        rows = load(path / "raw.jsonl")
        assert len(rows) == cfg["jobs"]
        assert {x["job"] for x in rows} == set(range(len(rows)))
        assert summarize(rows, gold) == reports[name]
        assert not any(x.get("foreign") or x.get("effects") for x in rows)
    crashes = load(root / "recovery.jsonl")
    assert len({(x["arm"], x["case"]) for x in crashes}) == 21
    assert all(x["owner_rejected"] and not x["duplicates"] for x in crashes)
