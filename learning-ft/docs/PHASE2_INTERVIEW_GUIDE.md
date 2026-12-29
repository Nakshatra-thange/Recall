# Phase 2 interview guide

**What is one example?** A conversation is an ordered dialogue with a private fixture and expected trajectory. The training split has 2400 conversations, 32640 messages and 15120 assistant decisions. Predicting only common short acknowledgements could lower loss while ignoring rarer corrections and state changes.

**How does teacher forcing work?** The model sees a gold conversation under a causal attention mask. Each position can use only earlier tokens and itself. A later assistant decision sees earlier tool results. No future receipt or hidden inventory is available. The model must eventually act on its own generated history, so validation loss cannot measure compounding errors.

**How is supervision bounded?** The native Qwen template places an assistant header before each body. We label the body and its closing im_end, including JSON tool requests. The tool response is masked but visible as context. In C00000 the 705 IDs have 365 supervised targets. The first target is at zero-based index 207. The assistant EOS positions are 297, 423, 533 and 703. The final separator is ignored. Labels remain aligned with input IDs. A causal-LM loss pairs logit 206 with label 207. Shifting the dataset too would train against the wrong token.

**Why split before rendering?** A translation can express the same task with no matching English n-grams. Put all translations and paraphrases of an event program in one group. Near-duplicate scanning is a second defense. A split can pass those checks while covering only one opening pattern, which is why additional independent scenarios matter.

**Why preserve long examples?** A 1024 cap covers only 46.33% of Hindi main conversations versus 72.73% of English. Truncating the rest could remove authorization or the only receipt. Preserve complete paths, bucket by length and provision for 2048 subject to later hardware pilots.

**What can still go wrong?** The generator and validator share policy assumptions. An internally consistent trace can sound unnatural. A rare error on a cancellation can be more serious than many minor wording errors. Evaluate outcomes, correction handling, authorization and false claims separately in a later approved phase. No empirical model quality follows from corpus statistics.
