from recept.datasets.pipeline import OUT

if __name__ == "__main__":
    for file in [
        "dataset_statistics",
        "token_statistics",
        "validation_results",
        "leakage_analysis",
    ]:
        print((OUT / f"{file}.json").read_text())
