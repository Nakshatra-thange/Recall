import json
from pathlib import Path
from recept.review import D, digest


def build() -> None:
    for name in ["calibration", "broader"]:
        rows = []
        for line in (D / f"{name}_sample.jsonl").read_text().splitlines():
            x = json.loads(line)
            assert x["split"] == "train"
            rows.append(dict(x, hash=digest(x)))
        html = (
            Path(__file__)
            .with_name("review.html")
            .read_text()
            .replace("__NAME__", name)
            .replace("__RUBRIC__", (D / "review_rubric.json").read_text())
            .replace(
                "__DATA__", json.dumps(rows, ensure_ascii=False).replace("<", r"\u003c")
            )
        )
        (D / f"{name}.html").write_text(html)


if __name__ == "__main__":
    build()
