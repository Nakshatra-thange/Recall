"""Build an isolated 2.1 dataset. Existing v2.0 files are read-only inputs."""

import json
from collections import Counter, defaultdict
from contextlib import ExitStack
from dataclasses import asdict
from pathlib import Path
from typing import Literal, Any
from recept.models import ROOT, REPORT, SPEC, tokenizer
from recept.datasets.schema import Conversation
from recept.datasets.generate import build
from recept.datasets.validate import validate
from recept.datasets.preprocess import encode, visible
from recept.datasets.pipeline import DATA, SPLITS, save, hashes
from recept.datasets.leakage import scan, features, entity, normalize
from recept.diversity.programs import candidates, variants, Program
from recept.diversity.stress import stress
from recept.diversity.trace import record, overlaps
from recept.diversity.statistics import sensitivity

OUT = ROOT / "reports/phase2_amendment01"
DEST = ROOT / "data_v2_1"
SEED = 17


class Amended(Conversation):
    dataset_version: Literal["2.1"] = "2.1"
    semantic_parent_id: str
    scenario_family_id: str
    linguistic_variant_id: str


def screen() -> dict[str, Any]:
    """All potential surfaces screened before selecting a single variant."""
    tok = tokenizer()
    lengths = []
    signatures = []
    for program in stress() + candidates():
        for v in (0, 1, 8, 11, 13):
            c = build(program, v, SEED)
            n = len(tok.apply_chat_template(visible(c), tokenize=True))
            if n > 2048:
                lengths.append([program.group, v, n])
            signatures.append(
                (program.split, program.group, program.path, *features(c))
            )
    index = {r[5]: r[1] for r in signatures}
    found = scan(signatures)
    if found["cross_split"]:
        raise ValueError(found["cross_split"])
    return dict(
        overflows=lengths, near=[[index[a], index[b]] for a, b in found["near"]]
    )


def plans() -> list[Program]:
    lengths, near = json.loads((OUT / "screening.json").read_text())
    excluded = {name for name, _, _ in lengths}
    # Prefer challenge then held-out then training in a near-match pair.
    priority = {"train": 0, "validation": 1, "test": 2, "challenge": 3}
    rank = {p.group: priority[p.split] for p in candidates() + stress()}
    for a, b in near:
        excluded.add(min((a, b), key=rank.__getitem__))
    if any(p.group in excluded for p in stress()):
        raise ValueError("revise stress program")
    buckets: dict[tuple[str, str], list[Program]] = defaultdict(list)
    for p in candidates():
        if p.group not in excluded:
            buckets[p.split, p.family].append(p)
    selected = []
    for (split, _), pool in buckets.items():
        n = 40 if split == "train" else 5
        # Interleave eligible continuations. Give each route its short paths first.
        by_route: dict[str, list[Program]] = defaultdict(list)
        for candidate in pool:
            by_route[candidate.group.split("-")[-1]].append(candidate)
        pool = [
            item
            for depth in range(12)
            for route in by_route.values()
            for item in route[depth : depth + 1]
        ]
        if len(pool) < n:
            raise ValueError("insufficient eligible routes")
        selected.extend(pool[:n])
    return selected + stress()


def blocked_smoke(c: Conversation, original: list[str]) -> bool:
    for m in c.messages:
        if m.role != "user":
            continue
        u = normalize(m.content)
        if u in original:
            return True
        a = set(entity.sub("#", u).split())
        for other in original:
            b = set(entity.sub("#", other).split())
            if len(a & b) >= 0.8 * len(a | b):
                return True
    return False


def compatible(c: Conversation) -> None:
    """Check trajectory prerequisites separately from fixture regeneration."""
    events = c.events
    for i, event in enumerate(events):
        prior = events[i - 1] if i else None
        if event == "yes" and prior not in ("offer", "propose_move", "propose_cancel"):
            raise ValueError("no proposal")
        if event in ("revise", "revoke") and prior != "held":
            raise ValueError("no suspended approval")
        if event == "held" and events[i + 1 : i + 2] not in (["revise"], ["revoke"]):
            raise ValueError("unresolved suspension")
    waiting = False
    for m in c.messages:
        if m.role != "assistant":
            continue
        obj = json.loads(m.content)
        if obj["act"] == "held":
            waiting = True
        elif waiting:
            if obj["slots"]["approved"] or obj["slots"]["checked"]:
                raise ValueError("stale authorization")
            waiting = False
        if (
            obj["call"]
            and obj["call"]["name"] == "check_availability"
            and obj["intent"] not in ("availability", "reschedule", "book")
        ):
            raise ValueError("unrelated availability intent")
    if waiting:
        raise ValueError("unfinished hold")
    if len(c.expected_tool_calls) > 8:
        raise ValueError("tool limit")
    if len(c.expected_final_backend_state.receipts) != sum(
        e in ("yes", "human") for e in events
    ) - sum(r.status in ("conflict", "invalid") for r in c.expected_tool_results):
        raise ValueError("consent/effect accounting")


def generate(dest: Path) -> None:
    if dest.exists():
        raise FileExistsError(dest)
    dest.mkdir(parents=True)
    (dest / "splits").mkdir()
    paths = plans()
    group_programs: dict[str, str] = {}
    config = []
    distribution: Counter[str] = Counter()
    with ExitStack() as stack:
        files = {
            s: stack.enter_context((dest / f"splits/{s}.jsonl").open("x"))
            for s in SPLITS
        }
        for p in paths:
            choices = variants(distribution[p.split])
            distribution[p.split] += 1
            config.append(dict(**asdict(p), variants=choices))
            for v in choices:
                c = build(p, v, SEED)
                compatible(c)
                validate(c, p)
                r = record(c)
                group = r["group"]
                if group_programs.setdefault(group, p.group) != p.group:
                    raise ValueError("equivalent decisions")
                if v == choices[0]:
                    canonical = group
                if group != canonical:
                    raise ValueError("variant changes problem")
                row = Amended.model_validate(
                    {
                        **c.model_dump(),
                        "conversation_id": "A01-" + c.conversation_id,
                        "scenario_group_id": group,
                        "scenario_family_id": r["family"],
                        "semantic_parent_id": r["parent"],
                        "linguistic_variant_id": f"{group}-{v}",
                        "validation_status": "automated_pass",
                    }
                )
                print(row.model_dump_json(), file=files[p.split])
    save(dest / "programs.json", config)
    save(dest / "schema.json", Amended.model_json_schema())


def materialize(dest: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    tok = tokenizer()
    original = [
        normalize(m["content"])
        for s in (REPORT / "inference_outputs.jsonl").read_text().splitlines()
        for m in json.loads(s)["messages"]
        if m["role"] == "user"
    ]
    programs = {p.group: p for p in plans()}
    expected = {
        entry["group"]: set(entry["variants"])
        for entry in json.loads((dest / "programs.json").read_text())
    }
    signatures = []
    rows = []
    ids: set[str] = set()
    variants_seen: set[str] = set()
    tokens: Counter[str] = Counter()
    maximum = 0
    with (dest / "processed_train.jsonl").open("x") as processed:
        for split in SPLITS:
            with (dest / f"splits/{split}.jsonl").open() as f:
                for line in f:
                    c = Amended.model_validate_json(line)
                    p = programs[c.template_id]
                    if (
                        not c.conversation_id.startswith("A01-")
                        or c.split != split
                        or c.conversation_id in ids
                        or c.linguistic_variant_id in variants_seen
                        or c.validation_status != "automated_pass"
                    ):
                        raise ValueError("identity")
                    ids.add(c.conversation_id)
                    variants_seen.add(c.linguistic_variant_id)
                    expected[p.group].remove(c.variant)
                    base = Conversation.model_validate(
                        {
                            **c.model_dump(include=set(Conversation.model_fields)),
                            "conversation_id": c.conversation_id.removeprefix("A01-"),
                            "scenario_group_id": p.group,
                        }
                    )
                    validate(base, p)
                    r = record(c)
                    if (
                        r["parent"],
                        r["family"],
                        r["group"],
                        f"{r['group']}-{c.variant}",
                    ) != (
                        c.semantic_parent_id,
                        c.scenario_family_id,
                        c.scenario_group_id,
                        c.linguistic_variant_id,
                    ):
                        raise ValueError("lineage drift")
                    if split in ("test", "challenge") and blocked_smoke(c, original):
                        raise ValueError("smoke overlap")
                    batch = encode(tok, c)
                    n = len(batch["labels"])
                    if n > 2048:
                        raise ValueError("overflow")
                    maximum = max(maximum, n)
                    tokens[split] += n
                    tokens[split + "_supervised"] += sum(
                        t != -100 for t in batch["labels"]
                    )
                    if split == "train":
                        print(json.dumps(batch, separators=(",", ":")), file=processed)
                    rows.append(r)
                    signatures.append(
                        (split, c.scenario_group_id, p.path, *features(c))
                    )
    if any(expected.values()):
        raise ValueError("missing rows")
    leak = scan(signatures)
    cross = overlaps(rows)
    if (
        leak["cross_split"]
        or leak["near"]
        or any(cross[k] for k in ("declared", "group", "parent"))
    ):
        raise ValueError("leakage", cross, leak)
    return rows, dict(
        **leak,
        overlap_signatures=cross,
        held_out_smoke_matches=0,
        passed=len(rows),
        max_tokens=maximum,
        token_totals=tokens,
    )


def inventory(rows: list[dict[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for r in rows:
        group = result.setdefault(
            r["group"],
            dict(
                semantic_parent_id=r["parent"],
                scenario_family_id=r["family"],
                split=r["split"],
                outcome_family=r["stratum"],
                facets=r["facets"],
                intents=r["intents"],
                capabilities=r["capabilities"],
                fingerprints={key: r[key] for key in r["facets"]},
                members=[],
            ),
        )
        group["members"].append(r["id"])
    return result


def baseline() -> list[dict[str, Any]]:
    with (DATA / "validated/corpus.jsonl").open() as f:
        return [record(Conversation.model_validate_json(line)) for line in f]


def ess(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        split: {
            k: sensitivity(
                list(Counter(r[k] for r in rows if r["split"] == split).values())
            )
            for k in ("declared", "group", "parent")
        }
        for split in SPLITS
    }


def build_release(dest: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    generate(dest)
    rows, leak = materialize(dest)
    save(
        dest / "manifest.json",
        dict(
            version="2.1",
            seed=SEED,
            tokenizer=SPEC.tokenizer_revision,
            sha256=hashes(dest),
        ),
    )
    return rows, leak
