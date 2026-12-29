"""Offline cluster estimators for complete observations. No model dependency."""

from collections import defaultdict
from dataclasses import dataclass
from statistics import mean
from math import isfinite
from typing import Literal, Any
import numpy as np


@dataclass(frozen=True)
class Observation:
    conversation: str
    group: str
    parent: str
    family: str
    language: str
    value: float


def paired(
    a: list[Observation], b: list[Observation] | None = None
) -> list[Observation]:
    """Return A minus B matched by conversation. Missing cases are errors."""

    def index(rows: list[Observation]) -> dict[str, Observation]:
        result = {r.conversation: r for r in rows}
        if not rows or len(result) != len(rows):
            raise ValueError("empty or duplicate IDs")
        tree: dict[tuple[str, str], str] = {}
        for r in rows:
            if not all(
                (r.conversation, r.group, r.parent, r.family, r.language)
            ) or not isfinite(r.value):
                raise ValueError("incomplete observation")
            for level, k, v in [
                ("group", r.group, r.parent),
                ("parent", r.parent, r.family),
            ]:
                if tree.setdefault((level, k), v) != v:
                    raise ValueError("inconsistent hierarchy")
        return result

    left = index(a)
    right = index(b) if b is not None else None
    if right is not None and left.keys() != right.keys():
        raise ValueError("unmatched pair")
    out = []
    for key, x in sorted(left.items()):
        y = right[key] if right else None
        if y and (x.group, x.parent, x.family, x.language) != (
            y.group,
            y.parent,
            y.family,
            y.language,
        ):
            raise ValueError("metadata mismatch")
        out.append(
            Observation(
                key,
                x.group,
                x.parent,
                x.family,
                x.language,
                x.value - (y.value if y else 0),
            )
        )
    return out


def aggregate(
    a: list[Observation], b: list[Observation] | None = None
) -> dict[str, Any]:
    rows = paired(a, b)
    result: dict[str, Any] = {"micro": mean(r.value for r in rows)}
    for field in ("group", "parent", "family", "language"):
        bins: dict[str, list[float]] = defaultdict(list)
        for r in rows:
            bins[getattr(r, field)].append(r.value)
        means = {k: mean(v) for k, v in bins.items()}
        result[field] = means if field == "language" else mean(means.values())
    return result


def bootstrap(
    a: list[Observation],
    b: list[Observation] | None = None,
    *,
    cluster: Literal["group", "parent"] = "parent",
    estimand: Literal["micro", "macro"] = "micro",
    repetitions: int = 10000,
    seed: int = 101,
) -> dict[str, Any]:
    if (
        cluster not in ("group", "parent")
        or estimand not in ("micro", "macro")
        or repetitions < 2
    ):
        raise ValueError("invalid bootstrap design")
    bins: dict[str, list[float]] = defaultdict(list)
    for r in paired(a, b):
        bins[getattr(r, cluster)].append(r.value)
    n = len(bins)
    sizes = np.array([len(v) for v in bins.values()])
    sums = np.array([sum(v) for v in bins.values()], dtype=float)
    if estimand == "macro":
        sums /= sizes
        sizes = np.ones_like(sizes)
    rng = np.random.default_rng(seed)
    draws = np.empty(repetitions)
    for i in range(0, repetitions, 128):
        indices = rng.integers(n, size=(min(128, repetitions - i), n))
        draws[i : i + len(indices)] = sums[indices].sum(axis=1) / sizes[indices].sum(
            axis=1
        )
    lo, hi = np.percentile(draws, 2.5), np.percentile(draws, 97.5)
    return dict(
        cluster=cluster,
        estimand=estimand,
        paired=b is not None,
        units=n,
        small_cluster_warning=n < 30,
        degenerate=bool(np.ptp(draws) == 0),
        estimate=float(sums.sum() / sizes.sum()),
        interval=[float(lo), float(hi)] if n > 1 else None,
        repetitions=repetitions,
        seed=seed,
    )


def sensitivity(sizes: list[int]) -> dict[str, Any]:
    if not sizes or min(sizes) < 1:
        raise ValueError("positive sizes required")
    n = sum(sizes)
    m = n / len(sizes)
    weighted = sum(k * k for k in sizes) / n
    return dict(
        n=n,
        clusters=len(sizes),
        mean_size=m,
        size_weighted_mean=weighted,
        rho={
            f"{rho:.2f}": dict(
                equal=n / (1 + (m - 1) * rho), unequal=n / (1 + (weighted - 1) * rho)
            )
            for rho in (0, 0.1, 0.25, 0.5, 0.75, 1.0)
        },
    )


def synthetic() -> dict[str, Any]:
    rng = np.random.default_rng(17)
    controls: dict[str, Any] = {"source": "synthetic statistical verification only"}
    for mode in (
        "independent",
        "perfect",
        "partial",
        "unequal",
        "identical",
        "constant_gain",
        "concentrated",
    ):
        a = []
        b = []
        for i in range(24):
            shared = float(i % 2)
            for j in range(40 if mode == "unequal" and i == 0 else 4):
                x = float(rng.integers(2))
                if mode in ("perfect", "unequal") or (
                    mode == "partial" and rng.random() < 0.6
                ):
                    x = shared
                y = x
                if mode == "constant_gain":
                    x, y = 0.75, 0.5
                if mode == "concentrated":
                    x, y = float(i < 2), 0.0
                args = (
                    f"{i}-{j}",
                    str(i),
                    str(i // 2),
                    str(i // 6),
                    ("en", "hi")[j % 2],
                )
                a.append(Observation(*args, x))
                b.append(Observation(*args, y))
        other = (
            b[::-1] if mode in ("identical", "constant_gain", "concentrated") else None
        )
        controls[mode] = dict(
            averages=aggregate(a, other),
            group_micro=bootstrap(a, other, cluster="group"),
            parent_micro=bootstrap(a, other),
            group_macro=bootstrap(a, other, cluster="group", estimand="macro"),
        )
    return controls
