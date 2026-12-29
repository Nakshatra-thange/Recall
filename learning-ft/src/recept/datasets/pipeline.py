"""Stream candidates, independently replay, tokenize and audit cross-split exposure."""

import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median
from typing import Any
from contextlib import ExitStack
from recept.models import ROOT, REPORT, SPEC, tokenizer
from recept.datasets.plans import main_plans
from recept.datasets.challenge import challenge_plans
from recept.datasets.generate import build
from recept.datasets.validate import validate
from recept.datasets.schema import Conversation
from recept.datasets.preprocess import encode
from recept.datasets.leakage import features, scan, normalize, entity
from recept.tools import wire

DATA = ROOT / "data"
OUT = ROOT / "reports/phase2"
SPLITS = ("train", "validation", "test", "challenge")


def save(p: Path, value: Any) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        + "\n"
    )


def hashes(base: Path) -> dict[str, str]:
    out = {}
    for p in sorted(base.rglob("*")):
        if p.is_file() and "manifests" not in p.relative_to(base).parts:
            with p.open("rb") as f:
                out[str(p.relative_to(base))] = sha256_file(f)
    return out


def sha256_file(f: Any) -> str:
    import hashlib

    return hashlib.file_digest(f, "sha256").hexdigest()


def distribution(rows: list[tuple[int, int]]) -> dict[str, Any]:
    def summary(values: list[int]) -> dict[str, Any]:
        values.sort()
        n = len(values)
        return dict(
            min=values[0],
            max=values[-1],
            mean=mean(values),
            median=median(values),
            total=sum(values),
            **{f"p{x}": values[math.ceil(x * n / 100) - 1] for x in (90, 95, 99)},
        )

    return dict(
        conversations=len(rows),
        tokens=summary([x for x, _ in rows]),
        supervised=summary([y for _, y in rows]),
        fit_percent={
            str(n): 100 * sum(x <= n for x, _ in rows) / len(rows)
            for n in [256, 512, 1024, 2048]
        },
    )


def precision() -> dict[str, Any]:
    def wilson(n: int, p: float) -> float:
        return (
            2
            * 1.96
            * math.sqrt(p * (1 - p) / n + 1.96**2 / (4 * n * n))
            / (1 + 1.96**2 / n)
        )

    return dict(
        assumptions="Independent conversations, hypothetical equal success rates, 95% two-sided intervals, 80% power, unapproved 0.02 margin",
        wilson_full_width={
            str(n): {str(p): wilson(n, p) for p in (0.5, 0.8, 0.9)}
            for n in (300, 150, 90, 60, 20)
        },
        paired={
            str(q): dict(
                half_width_300=1.96 * math.sqrt(q / 300),
                n_precision=math.ceil(q * (1.96 / 0.02) ** 2),
                n_power=math.ceil(q * ((1.96 + 0.84162) / 0.02) ** 2),
            )
            for q in (0.05, 0.1, 0.2, 0.3)
        },
    )


def review_csv(base: Path, sample: list[Conversation]) -> None:
    with (base / "review/sample.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "id",
                "language",
                "family",
                "difficulty",
                "outcome",
                "dialogue",
                "review_status",
                "naturalness",
                "facts",
                "tools",
                "coherence",
                "clarification",
                "corrections",
                "voice",
                "grounding",
                "notes",
            ]
        )
        for c in sample:
            writer.writerow(
                [
                    c.conversation_id,
                    c.language,
                    c.scenario_family,
                    c.difficulty,
                    c.expected_outcome,
                    "\n".join(m.role + " " + m.content for m in c.messages),
                    "pending",
                ]
                + [""] * 9
            )


def generate(base: Path = DATA, out: Path = OUT, seed: int = 17) -> None:
    for d in (
        "raw",
        "validated",
        "rejected",
        "splits",
        "schemas",
        "scenarios",
        "review",
        "manifests",
        "processed",
    ):
        (base / d).mkdir(parents=True, exist_ok=True)
    tok = tokenizer()
    plans = main_plans() + challenge_plans()
    save(base / "scenarios/paths.json", [vars(p) for p in plans])
    save(base / "schemas/conversation.json", Conversation.model_json_schema())
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    measured: dict[str, list[tuple[int, int]]] = defaultdict(list)
    leakage = []
    examples = []
    rejected = 0
    sample: list[Conversation] = []
    original = [
        normalize(m["content"])
        for s in (REPORT / "inference_outputs.jsonl").read_text().splitlines()
        for m in json.loads(s)["messages"]
        if m["role"] == "user"
    ]
    with ExitStack() as stack:
        files = {
            s: stack.enter_context((base / f"splits/{s}.jsonl").open("w"))
            for s in SPLITS
        }
        raw = stack.enter_context((base / "raw/candidates.jsonl").open("w"))
        passed = stack.enter_context((base / "validated/corpus.jsonl").open("w"))
        failed = stack.enter_context((base / "rejected/quarantine.jsonl").open("w"))
        processed = stack.enter_context((base / "processed/train.jsonl").open("w"))
        for p in plans:
            for v in range(15):
                try:
                    c = build(p, v, seed)
                    print(c.model_dump_json(), file=raw)
                    validate(c, p)
                    if p.split in ("test", "challenge"):
                        for m in c.messages:
                            if m.role != "user":
                                continue
                            u = normalize(m.content)
                            if u in original:
                                raise ValueError("smoke duplicate")
                            for other in original:
                                a, b = [
                                    set(entity.sub("#", w).split()) for w in (u, other)
                                ]
                                if len(a & b) >= 0.8 * len(a | b):
                                    raise ValueError("smoke variant")
                    batch = encode(tok, c)
                    n = len(batch["labels"])
                    if n > 2048:
                        raise ValueError("overflow")
                except Exception as exc:
                    print(
                        wire(
                            dict(
                                group=p.group,
                                variant=v,
                                error=str(exc),
                                kind=type(exc).__name__,
                            )
                        ),
                        file=failed,
                    )
                    rejected += 1
                    continue
                c.validation_status = "automated_pass"
                line = c.model_dump_json()
                print(line, file=passed)
                print(line, file=files[p.split])
                if p.split == "train":
                    print(wire(batch), file=processed)
                    if (p.index % 10 != 0 or p.index % 20 == 0) and v == [
                        1,
                        8,
                        13,
                        11,
                        3,
                    ][len(sample) % 5]:
                        if not sample or sample[-1].template_id != p.group:
                            sample.append(c)
                    if v in (0, 8, 13) and p.index == 0:
                        examples.append(
                            dict(id=c.conversation_id, language=c.language, **batch)
                        )
                leakage.append((p.split, p.group, p.path, *features(c)))
                info = (n, sum(i != -100 for i in batch["labels"]))
                scope = "challenge" if p.split == "challenge" else "main"
                for name in dict.fromkeys(
                    [
                        "all",
                        scope,
                        "split/" + p.split,
                        "family/" + p.family,
                        scope + "/" + c.language,
                        p.split + "/" + c.language,
                    ]
                ):
                    measured[name].append(info)
                for key in (
                    "language",
                    "difficulty",
                    "scenario_family",
                    "expected_outcome",
                ):
                    counts[scope + "/" + key][getattr(c, key)] += 1
                counts[scope + "/scripts"][c.provenance["script"]] += 1
                counts["splits"][p.split] += 1
                counts[p.split + "/languages"][c.language] += 1
                counts[p.split + "/roles"].update(m.role for m in c.messages)
                counts[scope + "/tools"].update(a.name for a in c.expected_tool_calls)
    # Select a training-only panel across all families, without touching holdouts.
    review_csv(base, sample)
    audit = scan(leakage)
    save(
        out / "leakage_analysis.json",
        dict(
            **audit,
            smoke_comparison="held-out caller turns against Phase 1 user turns, normalized and entity-masked word Jaccard >= .8",
        ),
    )
    save(out / "dataset_statistics.json", counts)
    save(
        out / "validation_results.json",
        dict(
            attempted=len(plans) * 15,
            passed=len(leakage),
            rejected=rejected,
            review=len(sample),
            human="pending",
        ),
    )
    save(
        out / "token_statistics.json", {k: distribution(v) for k, v in measured.items()}
    )
    save(out / "statistical_precision.json", precision())
    save(out / "loss_mask_examples.json", examples)
    save(
        base / "manifests/v2.json",
        dict(
            seed=seed,
            revision=SPEC.revision,
            groups={p.group: p.split for p in plans},
            sha256=hashes(base),
        ),
    )
    if rejected or audit["cross_split"] or audit["near"]:
        raise ValueError("inspect quarantine and cross-split findings")


def audit_files(base: Path = DATA) -> None:
    manifest = json.loads((base / "manifests/v2.json").read_text())
    if hashes(base) != manifest["sha256"]:
        raise ValueError("artifact digest mismatch")
    plans = {p.group: p for p in main_plans() + challenge_plans()}
    ids = set()
    rows = []
    for split in SPLITS:
        with (base / f"splits/{split}.jsonl").open() as f:
            for line in f:
                c = Conversation.model_validate_json(line)
                plan = plans[c.scenario_group_id]
                if (
                    c.conversation_id in ids
                    or c.split != split
                    or c.validation_status != "automated_pass"
                ):
                    raise ValueError("identity")
                validate(c, plan)
                rows.append((split, plan.group, plan.path, *features(c)))
                ids.add(c.conversation_id)
    result = scan(rows)
    if result["near"] or result["cross_split"]:
        raise ValueError("leakage")
    print(len(ids), "validated unique conversations")
