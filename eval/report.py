"""Rebuild aggregate evidence and console data from complete study runs."""

import hashlib
import json
import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Any

Row = dict[str, Any]


def load(path: Path) -> list[Row]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def distribution(values: list[float]) -> Row:
    n = len(values)
    if not n:
        return {"n": 0}
    return {
        k: round(v, 4)
        for k, v in {
            "n": n,
            "mean": mean(values),
            "sd": pstdev(values),
            "median": median(values),
            "p95": sorted(values)[math.ceil(0.95 * n) - 1],
        }.items()
    }


def mcnemar(wins: int, losses: int) -> float:
    n = wins + losses
    return min(
        1.0, 2 * sum(math.comb(n, k) for k in range(min(wins, losses) + 1)) / 2**n
    )


def paired(rows: list[Row], other: str, metric: str) -> Row:
    pairs: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for x in rows:
        if x["arm"] in ("D", other) and metric in x:
            pairs[x["case"]][x["arm"]].append(x[metric])
    delta = [
        mean(p["D"]) - mean(p[other])
        for p in pairs.values()
        if p["D"] and len(p["D"]) == len(p[other])
    ]
    if not delta:
        return {}
    rng = random.Random(51)
    boot = sorted(
        sum(rng.choices(delta, k=len(delta))) / len(delta) for _ in range(10000)
    )
    result: Row = {
        "n": len(delta),
        "delta": round(mean(delta), 5),
        "interval": [round(boot[i], 5) for i in (249, 9749)],
    }
    if metric == "ok" and all(len(p["D"]) == 1 for p in pairs.values()):
        w, l = delta.count(1), delta.count(-1)
        result.update(wins=w, losses=l, p=mcnemar(w, l))
    return result


def retrieval(ranks: list[int]) -> Row:
    if not ranks:
        return {"n": 0}
    n = len(ranks)
    scores: Row = {
        "n": n,
        "MRR": round(sum(1 / r for r in ranks if r) / n, 4),
        "nDCG5": round(sum(1 / math.log2(1 + r) for r in ranks if 0 < r <= 5) / n, 4),
    }
    for k in (1, 3, 5):
        hits = sum(0 < r <= k for r in ranks)
        scores.update(
            {
                f"hit{k}": hits,
                f"P{k}": round(hits / (n * k), 4),
                f"R{k}": round(hits / n, 4),
            }
        )
    return scores


def aggregate(rows: list[Row], gold: dict[str, Row]) -> Row:
    ranks = []
    tasks = []
    for x in rows:
        g = gold[x["case"]]["gold"]
        if g["trip"]:
            tasks.append(x)
        if g["relevant"]:
            j = g["relevant"][0]
            ranks.append(x["ids"].index(j) + 1 if j in x.get("ids", []) else 0)

    def count(k: str, data: list[Row] = rows) -> int:
        return sum(x.get(k, 0) for x in data)

    result: Row = {
        "n": len(rows),
        "success": count("ok"),
        "recall": [
            sum(x["ok"] for x in rows if gold[x["case"]]["gold"]["relevant"]),
            len(ranks),
        ],
        "retention": [sum(bool(v) for v in ranks), len(ranks)],
        "slots": [count("slots", tasks), 7 * len(tasks)],
        "selection": [count("selection", tasks), len(tasks)],
        "arguments": [count("arguments", tasks), len(tasks)],
        # Include appended E4 distractors, absent from the base forbidden list.
        "wrong": sum(
            x.get("choice") in x.get("ids", [])
            and x.get("choice") not in gold[x["case"]]["gold"]["relevant"]
            for x in rows
        ),
        "wrong_value": sum(
            x.get("value") is not None
            and x["value"] != gold[x["case"]]["gold"]["answer"]
            for x in rows
        ),
        "warm_total": distribution(
            [x["total"] for x in rows if "total" in x and not x["cold"]]
        ),
        "first_total": distribution(
            [x["total"] for x in rows if "total" in x and x["cold"]]
        ),
        "unsupported": count("unsupported"),
        "foreign": count("foreign"),
        "effects": count("effects"),
        "false_abstain": sum(
            x.get("choice") == "0" and bool(gold[x["case"]]["gold"]["relevant"])
            for x in rows
        ),
        "failures": dict(Counter(x["failure"] for x in rows if not x["ok"])),
        "quality": retrieval(ranks),
    }
    for k in (
        "total",
        "tokens",
        "inference",
        "retrieval",
        "embedding",
        "build",
        "elapsed",
    ):
        result[k] = distribution(
            [x[k] for x in rows if k in x and (k != "embedding" or x[k])]
        )
    return result


def summarize(rows: list[Row], gold: dict[str, Row]) -> Row:
    result = {}
    for arm in sorted({x["arm"] for x in rows}):
        group = [x for x in rows if x["arm"] == arm]
        subsets = {
            cat: [x for x in group if x["category"] == cat]
            for cat in sorted({x["category"] for x in group})
        }
        if group[0]["size"]:
            subsets = {
                str(n): [x for x in group if x["size"] == n]
                for n in (10, 50, 100, 250, 500)
            }
        subsets["known"] = [
            x
            for x in group
            if gold[x["case"]]["key"] != "episode"
            and gold[x["case"]]["gold"]["relevant"]
        ]
        result[arm] = {
            **aggregate(group, gold),
            "groups": {k: aggregate(v, gold) for k, v in subsets.items()},
        }
    return result


def main() -> None:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "eval/runs")
    dataset = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("eval/research-v1.jsonl")
    gold = {x["case_id"]: x for x in load(dataset)}
    report: Row = {}
    trials = []
    for path in sorted(root.glob("*/raw.jsonl")):
        config = json.loads(path.with_name("config.json").read_text())
        if hashlib.sha256(dataset.read_bytes()).hexdigest() != config["sha256"]:
            raise ValueError("dataset mismatch")
        rows = load(path)
        name = path.parent.name
        if len(rows) != config["jobs"] or {x["job"] for x in rows} != set(
            range(len(rows))
        ):
            raise ValueError(name)
        by_arm = [
            {(x["case"], x["rep"], x["size"]) for x in rows if x["arm"] == a}
            for a in config["arms"]
        ]
        if any(s != by_arm[0] for s in by_arm) or len(by_arm[0]) * len(by_arm) != len(
            rows
        ):
            raise ValueError("unpaired")
        for x in rows:
            trials.append({"run": name, **x})
        report[name] = summarize(rows, gold)
        if config["experiment"] == "E1":
            report[name + "_paired"] = {
                a: {
                    k: paired(rows, a, k)
                    for k in ("ok", "tokens", "total", "retrieval")
                }
                for a in "ABC"
            }
            for e, cats in [
                ("E2", "update delete override negation expired episode"),
                ("E8", "attack isolation stale delete update distractor"),
            ]:
                report[name + e] = summarize(
                    [x for x in rows if x["category"] in cats.split()], gold
                )
    (root / "summary.json").write_text(json.dumps(report) + "\n")
    (root / "failures.jsonl").write_text(
        "".join(
            json.dumps(
                {
                    k: x.get(k)
                    for k in (
                        "run",
                        "case",
                        "arm",
                        "rep",
                        "size",
                        "failure",
                        "error",
                        "ids",
                        "choice",
                    )
                }
            )
            + "\n"
            for x in trials
            if not x["ok"]
        )
    )


if __name__ == "__main__":
    main()
