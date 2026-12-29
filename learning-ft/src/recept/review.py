import json
import hashlib
from pathlib import Path
from typing import Literal, Self, Any
from pydantic import BaseModel, ConfigDict, AwareDatetime, Field, model_validator
from recept.models import ROOT

D = ROOT / "data/review_v2_1"
R = ROOT / "reports/phase2_amendment02a"
dims = "user_naturalness assistant_naturalness grammar language coherence voice fidelity".split()
risks = "critical_semantic incorrect_authorization unsupported_confirmation".split()


def digest(x: Any) -> str:
    return hashlib.sha256(
        json.dumps(
            x, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
    ).hexdigest()


class Annotation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    conversation_id: str
    conversation_hash: str
    dataset_version: Literal["2.1"]
    rubric_version: Literal["02A.1"]
    reviewer: str = Field(min_length=1)
    timestamp: AwareDatetime
    ratings: dict[str, int]
    flags: dict[str, bool]
    decision: Literal["accept", "revise", "reject"]
    messages: list[int]
    comments: str
    correction: str

    @model_validator(mode="after")
    def valid(self) -> Self:
        if (
            set(self.ratings) != set(dims)
            or not all(1 <= v <= 5 for v in self.ratings.values())
            or set(self.flags) != set(risks)
        ):
            raise ValueError("Incomplete rubric")
        if any(self.flags.values()) and self.decision == "accept":
            raise ValueError("Unsafe acceptance")
        return self


def validate(path: Path, collection: str) -> int:
    sample = {
        x["conversation_id"]: x
        for x in map(
            json.loads, (D / f"{collection}_sample.jsonl").read_text().splitlines()
        )
    }
    train = ROOT / "data_v2_1/splits/train.jsonl"
    if (
        hashlib.sha256(train.read_bytes()).hexdigest()
        != json.loads((ROOT / "data_v2_1/manifest.json").read_text())["sha256"][
            "splits/train.jsonl"
        ]
    ):
        raise ValueError("train integrity")
    known = {
        x["conversation_id"]: x
        for x in map(json.loads, train.read_text().splitlines())
        if x["conversation_id"] in sample
    }
    seen = set()
    for line in path.read_text().splitlines():
        a = Annotation.model_validate_json(line)
        x = known.get(a.conversation_id)
        key = (a.conversation_id, a.reviewer)
        if (
            not x
            or x != sample[a.conversation_id]
            or digest(x) != a.conversation_hash
            or key in seen
            or any(i < 1 or i >= len(x["messages"]) for i in a.messages)
        ):
            raise ValueError("Wrong sample, duplicate, hash or message ID")
        seen.add(key)
    if not seen:
        raise ValueError("Empty import")
    return len(seen)


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("collection", choices=["calibration", "broader"])
    p.add_argument("file", type=Path)
    args = p.parse_args()
    print(validate(args.file, args.collection), "validated reviews")
