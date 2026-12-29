"""Release audit and sensitivity to a coarser, opening-agnostic grouping."""

from collections import Counter, defaultdict
import json
from typing import Any
from recept.datasets.pipeline import DATA, hashes, save, SPLITS, sha256_file
from recept.diversity.build import OUT, DEST, Amended, baseline, compatible, plans
from recept.diversity.trace import record, fingerprint, report
from recept.diversity.statistics import sensitivity
from recept.models import ROOT


def coarsen(rows: list[dict[str, Any]]) -> dict[str, Any]:
    splits: dict[str, Counter[str]] = defaultdict(Counter)
    owners: dict[str, set[str]] = defaultdict(set)
    for r in rows:
        tail = r["facets"]["decisions"][len(r["opening"]) :]
        key = fingerprint(tail)
        splits[r["split"]][key] += 1
        owners[key].add(r["split"])
    return dict(
        distinct=len(owners),
        shared_across_splits=sum(len(s) > 1 for s in owners.values()),
        within={
            s: dict(
                distinct=len(v),
                shared_with_train=len(v.keys() & splits["train"].keys())
                if s != "train"
                else None,
                ess=sensitivity(list(v.values())),
            )
            for s, v in splits.items()
        },
    )


def audit() -> None:
    lines = (OUT / "v2_evidence/original.sha256").read_text().splitlines()
    for line in lines:
        checksum, name = line.split(maxsplit=1)
        with (ROOT / name).open("rb") as f:
            if sha256_file(f) != checksum:
                raise ValueError(name)
    if hashes(DATA) != json.loads((DATA / "manifests/v2.json").read_text())["sha256"]:
        raise ValueError("v2 altered")
    actual = hashes(DEST)
    recorded = json.loads((OUT / "reproducibility.json").read_text())
    if actual != recorded["build1"] or actual != recorded["build2"]:
        raise ValueError("amended artifacts changed")
    rows = []
    family_counts: Counter[str] = Counter()
    for s in SPLITS:
        with (DEST / f"splits/{s}.jsonl").open() as f:
            for line in f:
                c = Amended.model_validate_json(line)
                compatible(c)
                rows.append(record(c))
                family_counts[c.scenario_family] += 1
    original = baseline()
    result: dict[str, Any] = {
        "verified_original_files": len(lines),
        "verified_new_files": len(actual),
        "selected_programs": len(plans()),
        "families": dict(family_counts),
    }
    for name, values in (("original", original), ("amended", rows)):
        output = report(values)
        if json.loads(json.dumps(output)) != json.loads(
            (OUT / f"{name}_diversity.json").read_text()
        ):
            raise ValueError("summary drift")
        result[name] = coarsen(values)
    save(OUT / "coarser_sensitivity.json", result)
    print("Preservation, amended releases and diversity reports verified.")


if __name__ == "__main__":
    audit()
