import json
from recept.models import tokenizer
from recept.datasets.pipeline import OUT

if __name__ == "__main__":
    tok = tokenizer()
    for example in json.loads((OUT / "loss_mask_examples.json").read_text()):
        for i, (token, label) in enumerate(
            zip(example["input_ids"], example["labels"], strict=True)
        ):
            print(example["id"], i, tok.convert_ids_to_tokens(token), label)
