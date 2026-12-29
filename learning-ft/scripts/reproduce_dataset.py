"""Independently regenerate in a fresh local directory and compare byte hashes."""

from pathlib import Path
from tempfile import TemporaryDirectory
from recept.datasets.pipeline import DATA, OUT, generate, hashes, save, audit_files

if __name__ == "__main__":
    with TemporaryDirectory(dir=".cache") as root:
        data = Path(root) / "data"
        reports = Path(root) / "reports"
        generate(data, reports)
        first = hashes(DATA)
        second = hashes(data)
        equal = (
            first == second
            and (DATA / "manifests/v2.json").read_bytes()
            == (data / "manifests/v2.json").read_bytes()
        )
        summaries = {
            k: (OUT / k).read_bytes() == (reports / k).read_bytes()
            for k in hashes(reports)
        }
        save(
            OUT / "reproducibility.json",
            dict(
                first=first,
                second=second,
                manifest_and_data_match=equal,
                report_matches=summaries,
            ),
        )
        if not equal or not all(summaries.values()):
            raise ValueError("nondeterminism")
        audit_files(DATA)
