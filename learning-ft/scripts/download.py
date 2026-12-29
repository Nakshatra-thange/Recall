"""Explicit, primary-only download. No network calls in inference."""

import json
from huggingface_hub import hf_hub_download
from recept.models import CACHE, PRIMARY, ROOT, SPEC, verify

for name in json.loads((ROOT / "configs/models/sha256.json").read_text()):
    hf_hub_download(PRIMARY, name, revision=SPEC.revision, local_dir=CACHE, token=False)
verify()
