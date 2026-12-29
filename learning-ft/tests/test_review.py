import json
from pathlib import Path
from typing import Any
import pytest
from recept.review import D, Annotation, digest, dims, risks, validate


def fixture() -> dict[str, Any]:
    return dict(
        conversation_id="synthetic",
        conversation_hash="test",
        dataset_version="2.1",
        rubric_version="02A.1",
        reviewer="synthetic",
        timestamp="2026-12-24T01:00:00Z",
        ratings=dict.fromkeys(dims, 4),
        flags=dict.fromkeys(risks, False),
        decision="accept",
        messages=[],
        comments="",
        correction="",
    )


@pytest.mark.parametrize(
    "edit",
    [
        {"ratings": {}},
        {"flags": dict.fromkeys(risks, True)},
        {"dataset_version": "2.0"},
        {"rubric_version": "old"},
        {"reviewer": " "},
        {"ratings": dict.fromkeys(dims, 6)},
        {"decision": "pending"},
    ],
)
def test_invalid_review(edit: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        Annotation.model_validate_json(json.dumps(fixture() | edit))


@pytest.mark.integration
def test_import(tmp_path: Path) -> None:
    seen = set()
    for name, n in [("calibration", 30), ("broader", 150)]:
        rows = list(
            map(json.loads, (D / f"{name}_sample.jsonl").read_text().splitlines())
        )
        assert len(rows) == n
        for r in rows:
            assert r["split"] == "train" and r["scenario_group_id"] not in seen
            seen.add(r["scenario_group_id"])
    x = rows[0]
    a = fixture() | dict(
        conversation_id=x["conversation_id"], conversation_hash=digest(x)
    )
    path = tmp_path / "test.jsonl"
    path.write_text(json.dumps(a))
    assert validate(path, "broader") == 1
    with pytest.raises(ValueError):
        validate(path, "calibration")
    edits: list[dict[str, Any]] = [
        dict(conversation_hash="wrong"),
        dict(messages=[999]),
        dict(conversation_id="fake"),
    ]
    for edit in edits:
        path.write_text(json.dumps(a | edit))
        with pytest.raises(ValueError):
            validate(path, "broader")
    path.write_text((json.dumps(a) + "\n") * 2)
    with pytest.raises(ValueError):
        validate(path, "broader")
