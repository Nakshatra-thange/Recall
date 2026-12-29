from recept.diversity.trace import report
from recept.diversity.statistics import synthetic
from tempfile import TemporaryDirectory
from pathlib import Path
import json
import argparse
from recept.datasets.pipeline import hashes, save
from recept.diversity.build import (
    OUT,
    DEST,
    build_release,
    baseline,
    ess,
    screen,
    inventory,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify-screen", action="store_true")
    args = parser.parse_args()
    if args.verify_screen:
        found = screen()
        if [found["overflows"], found["near"]] != json.loads(
            (OUT / "screening.json").read_text()
        ):
            raise ValueError("screen drift")
    before = baseline()
    save(OUT / "original_diversity.json", report(before))
    save(OUT / "original_traces.json", inventory(before))
    save(OUT / "statistical_verification.json", synthetic())
    with TemporaryDirectory(dir=".cache") as work:
        root = Path(work)
        first = root / "one"
        after, leak = build_release(first)
        save(OUT / "leakage_analysis.json", leak)
        save(OUT / "amended_diversity.json", report(after))
        save(OUT / "semantic_hierarchy.json", inventory(after))
        save(
            OUT / "effective_sample_size.json",
            dict(original=ess(before), amended=ess(after)),
        )
        second = root / "two"
        again, check = build_release(second)
        if after != again or leak != check or hashes(first) != hashes(second):
            raise ValueError("generation mismatch")
        if DEST.exists():
            if hashes(first) != hashes(DEST):
                raise ValueError("preserving existing release")
        else:
            first.rename(DEST)
        save(
            OUT / "reproducibility.json",
            dict(
                build1=hashes(DEST),
                build2=hashes(second),
                trace_match=True,
                validation_match=True,
            ),
        )
        (OUT / "manifest.json").write_bytes((DEST / "manifest.json").read_bytes())
        print("Two identical builds", len(after))


if __name__ == "__main__":
    main()
