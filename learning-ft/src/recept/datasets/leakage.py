import re
import unicodedata
from collections import Counter, defaultdict
from hashlib import sha256
from typing import Any
import json
from recept.datasets.schema import Conversation
from recept.datasets.generate import NAMES, HINAMES, SERVICES


def normalize(s: str) -> str:
    return " ".join(unicodedata.normalize("NFC", s).casefold().split())


def digest(s: str) -> str:
    return sha256(s.encode()).hexdigest()


entity = re.compile(
    r"(?<!\w)(?:"
    + "|".join(
        map(
            re.escape,
            sorted(
                [
                    x.casefold()
                    for x in NAMES + HINAMES + [s for group in SERVICES for s in group]
                ],
                key=len,
                reverse=True,
            ),
        )
    )
    + r")(?!\w)|[br][0-9a-f]{5,}|\d+|\b(nine|ten|eleven|two|three|four|five)\b",
    re.I,
)


def features(c: Conversation) -> tuple[str, str, str, str]:
    raw = "\n".join(m.content for m in c.messages if m.role != "system")
    spoken = []
    for m in c.messages:
        if m.role == "user":
            spoken.append(m.content)
        if m.role == "assistant" and json.loads(m.content)["text"]:
            spoken.append(json.loads(m.content)["text"])
    delex = entity.sub("#", normalize(" ".join(spoken)))
    return digest(raw), digest(normalize(raw)), digest(delex), delex


def scan(rows: list[tuple[str, str, str, str, str, str, str]]) -> dict[str, Any]:
    """Exact Jaccard threshold join over unique delexicalized dialogues."""
    conflicts: list[tuple[str, str]] = []
    counts = {}
    for i, name in [
        (1, "group"),
        (2, "event"),
        (3, "exact"),
        (4, "normalized"),
        (5, "delexicalized"),
    ]:
        owners: dict[str, set[str]] = defaultdict(set)
        for r in rows:
            owners[r[i]].add(r[0])
        counts[name] = len(owners)
        conflicts.extend((name, k) for k, v in owners.items() if len(v) > 1)
    strings = {r[6]: r[0] for r in rows}
    grams = [{s[i : i + 5] for i in range(len(s) - 4)} for s in strings]
    freq: Counter[str] = Counter()
    for g in grams:
        freq.update(g)
    postings: dict[str, list[int]] = defaultdict(list)
    names = list(strings)
    near = []
    for i, g in enumerate(grams):
        candidates: set[int] = set()
        # Sets meeting 0.8 Jaccard must share a prefix element in a global ordering.
        for token in sorted(g, key=lambda k: (freq[k], k))[
            : len(g) - (4 * len(g) + 4) // 5 + 1
        ]:
            candidates.update(postings[token])
            postings[token].append(i)
        for j in sorted(candidates):
            if strings[names[i]] == strings[names[j]]:
                continue
            if 5 * min(len(g), len(grams[j])) < 4 * max(len(g), len(grams[j])):
                continue
            shared = len(g & grams[j])
            if 5 * shared >= 4 * (len(g) + len(grams[j]) - shared):
                near.append((digest(names[i]), digest(names[j])))
    return dict(unique=counts, cross_split=conflicts, near=near, threshold=0.8)
