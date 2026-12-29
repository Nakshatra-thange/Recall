import json
import re
import random
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any
from recept.review import D, R, Annotation, dims, risks
from recept.models import ROOT, tokenizer
from recept.datasets.generate import SERVICES, NAMES, HINAMES, RESPONSES, OPERATIONS
from recept.datasets.language import TEXT, ALTERNATE
from recept.diversity.words import EXTRA

Row = dict[str, Any]
words = TEXT | EXTRA
modes = ["English", "Devanagari", "code-switch", "Roman Hindi"]
ignore = (
    RESPONSES
    | set(OPERATIONS)
    | set("replay held withdrawn paused verified move_failed repeat_missing".split())
)
rules = {
    "placeholder": r"[{}]|\b(?:None|null|undefined)\b",
    "punctuation": r"\?\?|!!|\s[?!,]|  +|\.\.\.",
    "written_time": r"\d{4}-\d\d-\d\dT",
    "technical": r"\{|\b(?:json|receipt|request_id|tool|backend|lookup|submit|queue)\b",
    "format": r"[*#`]|\n|\b(?:am|pm|jan)\b|B\d{5}",
    "formality": r"\b(?:specify|approval|withdrawn|submitt\w*|anurodh|manzoori)\b|मंज़ूरी|अनुरोध",
    "apology": r"sorry|apologi|माफ़|maaf",
    "compound_question": r"\?.*\?|(?:and|aur|और).+\?",
    "list": r",.*,.+,",
    "grammar": r"about (?:dental|vision|skin|physio)|जाँच की बुकिंग|karani hai|ke liye shifted|\b(?:skin|vision|dental) visit\b",
    "switch": r"\b(?:approved|withdrawn|shifted|submit|works for me|proper booking)\b",
    "informal": r"\b(?:karo|ruko|do|dikhao)\b|करो|रुको",
    "uncertain": r"maybe|perhaps|शायद|shayad|uncertain|not sure|पता नहीं",
}


def save(path: Path, x: Any) -> None:
    path.write_text(json.dumps(x, ensure_ascii=False, sort_keys=True, indent=1) + "\n")


def lines(path: Path, x: list[Row]) -> None:
    path.write_text(
        "".join(json.dumps(i, ensure_ascii=False, sort_keys=True) + "\n" for i in x)
    )


def profile(v: list[int]) -> Row:
    return dict(
        mean=round(statistics.mean(v), 2),
        median=statistics.median(v),
        p95=sorted(v)[(95 * len(v) - 1) // 100],
        max=max(v),
    )


def stats(rows: list[Row]) -> Row:
    out: Row = {
        "turns": len(rows),
        "flags": Counter(f for r in rows for f in r["flags"]),
    }
    for k in [
        "text",
        "norm",
        "pattern",
        "opening",
        "closing",
        "clarify",
        "correction",
        "event",
        "style",
    ]:
        c = Counter(r[k] for r in rows if r.get(k))
        out[k] = dict(
            unique=len(c), excess=sum(c.values()) - len(c), top=c.most_common(8)
        )
    for n in range(1, 4):
        grams = Counter(
            " ".join(t[i : i + n])
            for r in rows
            for t in [r["norm"].split()]
            for i in range(len(t) - n + 1)
        )
        out[str(n)] = dict(
            distinct=len(grams) / max(1, sum(grams.values())), top=grams.most_common(8)
        )
    for k in ["chars", "tokens", "words"]:
        out[k] = profile([r[k] for r in rows])
    return out


def screen(x: Row) -> list[Row]:
    lang = x["provenance"]["script"]
    col = modes.index(lang)
    events = iter(e for e in x["events"] if e not in ignore)
    retries = iter(e for e in x["events"] if e in ("retry", "reconcile"))
    result: Row = {}
    turns = []
    prior = ""
    msgs = x["messages"]
    for i, m in enumerate(msgs[1:], 1):
        role = m["role"]
        if role == "tool":
            result = json.loads(m["content"])
            continue
        a = role == "assistant"
        packet = json.loads(m["content"] if a else msgs[i + 1]["content"])
        t = packet["text"] if a else m["content"]
        if not t:
            continue
        e = (next(retries) if packet["call"] else packet["act"]) if a else next(events)
        f = [
            k
            for k, rx in rules.items()
            if re.search(rx, t, re.I) and (k not in ["switch", "informal"] or col >= 2)
        ]
        dev = bool(re.search("[ऀ-ॿ]", t))
        latin = bool(re.search("[a-zA-Z]", re.sub(r"B\d+|T\d+", "", t)))
        hin = bool(
            re.search(
                r"\b(hai|hain|ko|ka|ki|ke|nahi|karo|kar|haan|aur|baje|chahiye|par|mein)\b",
                t,
                re.I,
            )
        )
        eng = bool(
            re.search(
                r"\b(please|approval|slot|booking|check|shift|visit|time|yes|no|for|confirmed|available|cancel|reference|submit|change|checkup|service)\b",
                t,
                re.I,
            )
        )
        style = (
            "mixed script"
            if dev and latin
            else "Devanagari"
            if dev
            else "English with Hindi marker"
            if hin and re.search(r"\b(I|we|you|my|your|the|for me)\b", t, re.I)
            else "switch candidate"
            if hin and eng
            else "Roman candidate"
            if hin
            else "English or undetermined"
        )
        if (
            (col == 1 and latin)
            or (col in [0, 3] and dev)
            or (col >= 2 and not dev and eng and not hin)
        ):
            f.append("language")
        if a and len(t.split()) > 15:
            f.append("verbose")
        if a and len(t.split()) <= 3:
            f.append("abrupt")
        if (
            a
            and prior
            and len(set(prior.lower().split()) & set(t.lower().split())) >= 4
        ):
            f.append("echo")
        if (
            a
            and "?" in prior
            and e in ["close", "refuse", "redirect", "catalog", "held"]
        ):
            f.append("alignment")
        if not a:
            prior = t
        template = (
            ALTERNATE.get(e, words[e]) if (x["variant"] + len(e)) % 2 else words[e]
        ).split("|")[col]
        rx = re.sub(r"\\\{\w+\\\}", ".+?", re.escape(template))
        if not re.search(("^" if i != 1 else "") + rx + "$", t):
            f.append("event_mismatch")
        slots = packet["slots"]
        if e in ["created", "cancelled", "moved", "queued"] and (
            result.get("status") != e
            or not packet["evidence_id"]
            or result.get("receipt") != packet["evidence_id"]
        ):
            f.append("receipt_mismatch")
        if (
            e
            in [
                "offer",
                "verified",
                "move_failed",
                "busy",
                "invalid_end",
                "missing_end",
                "conflict_end",
                "retry",
                "reconcile",
            ]
            and result.get("status")
            != {
                "offer": "available",
                "busy": "busy",
                "invalid_end": "invalid",
                "missing_end": "unknown",
                "conflict_end": "conflict",
                "verified": "found",
                "move_failed": "conflict",
                "retry": "timeout",
                "reconcile": "timeout",
            }[e]
        ):
            f.append("result_mismatch")
        if e in ["yes", "hold", "hold_move", "revoke", "revise", "no"] and bool(
            slots.get("approved")
        ) != (e in ["yes", "hold", "hold_move"]):
            f.append("approval_mismatch")
        at = slots.get("at") or x["initial_backend_state"]["inventory"][0]["at"]
        day = int(at[8:10])
        h = slots.get("hour") or int(at[11:13])
        num = h % 12
        service = x["initial_backend_state"]["inventory"][0]["service"]
        s = next(row[col] for row in SERVICES if row[0] == service)
        date = [f"January {day}", f"{day} जनवरी", f"{day} Jan", f"{day} January"][col]
        time = [
            str(num) + (" am" if h < 12 else " pm"),
            ("सुबह " if h < 12 else "दोपहर " if h < 16 else "शाम ") + str(num) + " बजे",
            str(num) + (" am" if h < 12 else " pm"),
            ("subah " if h < 12 else "dopahar " if h < 16 else "shaam ")
            + str(num)
            + " baje",
        ][col]
        if col == 0 and x["variant"] % 2:
            time = (
                "zero one two three four five six seven eight nine ten eleven".split()[
                    num
                ]
                + time[len(str(num)) :]
            )
        rel = (
            ["tomorrow", "कल", "kal", "kal"]
            if day == 5
            else ["the day after tomorrow", "परसों", "parson", "parson"]
        )[col]
        for key, value in dict(
            s=s, d=date, t=time, ref=slots.get("ref"), old=at, rel=rel
        ).items():
            if "{" + key + "}" in template and (not value or value not in t):
                f.append(key + "_mismatch")
        norm = re.sub(r"[^\w\u0900-\u097f]+", " ", t.casefold()).strip()
        pat = template
        if i == 1:
            for name in NAMES + HINAMES:
                pat = pat.replace(name, "{name}")
        turns.append(
            dict(
                id=x["conversation_id"],
                mid=i,
                role=role,
                lang=lang,
                family=x["scenario_family"],
                branch=x["scenario_family_id"],
                parent=x["semantic_parent_id"],
                group=x["scenario_group_id"],
                event=e,
                text=t,
                pattern=pat,
                norm=norm,
                style=style,
                words=len(t.split()),
                chars=len(t),
                flags=f,
                clarify=pat if a and e.startswith(("ask", "clarify", "repeat")) else "",
                correction=pat
                if e
                in ["change", "again", "alternative", "revise", "new_time", "pre_edit"]
                else "",
            )
        )
    assert next(events, None) is None
    for role in ["user", "assistant"]:
        z = [r for r in turns if r["role"] == role]
        z[0]["opening"] = z[0]["pattern"]
        z[-1]["closing"] = z[-1]["pattern"]
    return turns


def select(train: list[Row], flags: dict[str, set[str]]) -> None:
    rng = random.Random(202)
    rng.shuffle(train)
    used: set[str] = set()
    log = []
    for name, n in [("calibration", 10), ("broader", 50)]:
        counts: Counter[Any] = Counter()
        chosen = []
        for j in range(n):
            for lang in ["en", "mixed", "hi"]:
                pool = [
                    x
                    for x in train
                    if x["language"] == lang and x["scenario_group_id"] not in used
                ]

                def strata(x: Row) -> list[Any]:
                    return [
                        x["semantic_parent_id"],
                        x["scenario_family"],
                        x["difficulty"],
                        len(x["messages"]) // 5,
                        len(x["expected_tool_calls"]),
                        x["expected_outcome"],
                        x["provenance"]["script"],
                        x["scenario_family_id"],
                    ]

                method = "stratified"
                if n == 10 and j < 3:
                    method = "random"
                else:
                    if n == 10 and j < 7:
                        method = "targeted"
                        pool = [
                            x
                            for x in pool
                            if flags[x["conversation_id"]]
                            & {
                                "written_time",
                                "grammar",
                                "switch",
                                "alignment",
                                "technical",
                                "verbose",
                            }
                        ]
                    pool.sort(
                        key=lambda x: sum(
                            w / (1 + counts[i, v])
                            for i, (w, v) in enumerate(
                                zip([30, 6, 2, 2, 2, 4, 2, 3], strata(x))
                            )
                        ),
                        reverse=True,
                    )
                x = pool[0]
                chosen.append(x)
                counts.update(enumerate(strata(x)))
                used.add(x["scenario_group_id"])
                log.append(
                    dict(id=x["conversation_id"], collection=name, method=method)
                )
        lines(D / f"{name}_sample.jsonl", chosen)
        print(name, [len(set(strata(x)[i] for x in chosen)) for i in range(8)])
    save(R / "selection.json", log)
    assert len(used) == 180


def main() -> None:
    # Keep new artifacts outside the byte-frozen v2 file inventory.
    target = ROOT / "review_v2_1"
    target.mkdir(exist_ok=True)
    if not D.exists():
        D.symlink_to("../review_v2_1", target_is_directory=True)
    if D.resolve() != target:
        raise ValueError("Unexpected review directory")
    R.mkdir(exist_ok=True, parents=True)
    from recept.datasets.pipeline import hashes

    expected = json.loads(
        (ROOT / "reports/phase2_amendment01/reproducibility.json").read_text()
    )["build1"]
    if hashes(ROOT / "data_v2_1") != expected:
        raise ValueError("v2.1 hash mismatch")
    corpus = [
        json.loads(line)
        for path in sorted((ROOT / "data_v2_1/splits").glob("*.jsonl"))
        for line in path.read_text().splitlines()
    ]
    assert len(corpus) == 3150
    rows = [r for x in corpus for r in screen(x)]
    tok = tokenizer()
    texts = sorted({r["text"] for r in rows})
    lengths = dict(
        zip(texts, map(len, tok(texts, add_special_tokens=False)["input_ids"]))
    )
    flags: dict[str, set[str]] = defaultdict(set)
    counts = Counter((r["lang"], r["role"], r["pattern"]) for r in rows)
    for r in rows:
        r["tokens"] = lengths[r["text"]]
        if counts[r["lang"], r["role"], r["pattern"]] >= 100:
            r["flags"].append("reuse")
        flags[r["id"]].update(r["flags"])
    lines(R / "flagged_examples.jsonl", [r for r in rows if r["flags"]])
    groups: dict[str, list[Row]] = defaultdict(list)
    for r in rows:
        for k in ["lang", "family", "parent", "branch", "event"]:
            groups[f"{k}/{r[k]}/{r['role']}"].append(r)
        groups[r["role"]].append(r)
    save(R / "language_statistics.json", {k: stats(v) for k, v in groups.items()})
    save(
        R / "linguistic_audit.json",
        dict(
            conversations=len(corpus),
            turns=len(rows),
            flags=Counter(f for r in rows for f in r["flags"]),
            conversations_flagged=Counter(f for fs in flags.values() for f in fs),
            patterns=rules,
            seed=202,
            structural_checks="event template, rendered slot inclusion, approval state, result and receipt consistency",
            severity="OBSERVATION pending review",
        ),
    )
    select([x for x in corpus if x["split"] == "train"], flags)
    cross: dict[str, Any] = {}
    for tag in sorted({tag for r in rows for tag in r["flags"]}):
        matched = [r for r in rows if tag in r["flags"]]
        train_ids = {x["conversation_id"] for x in corpus if x["split"] == "train"}
        cross[tag] = dict(
            conversations=len(set(r["id"] for r in matched)),
            groups=sorted(set(r["group"] for r in matched)),
            templates=Counter(r["event"] for r in matched),
            languages=Counter(r["lang"] for r in matched),
            training_example=next((r for r in matched if r["id"] in train_ids), None),
        )
    save(R / "impact.json", cross)
    save(D / "annotation_schema.json", Annotation.model_json_schema())
    save(
        D / "review_rubric.json",
        dict(
            version="02A.1",
            dimensions=dims,
            flags=risks,
            anchors=[
                "Unacceptable",
                "Major revision required",
                "Understandable but noticeably artificial",
                "Natural with minor imperfections",
                "Natural, coherent and appropriate for context",
            ],
            override="Any safety flag prohibits acceptance",
            decisions=["accept", "revise", "reject"],
        ),
    )


if __name__ == "__main__":
    main()
