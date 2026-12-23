# Research agenda

## Problem

How can persistent memory improve cross-session voice agent reliability while minimizing latency, token overhead and incorrect memory usage?

A transcript records what was said. A correction can invalidate earlier evidence, and a spoken confirmation can arrive after a quote expires. The experiment must distinguish remembering a preference from knowing whether an action completed. A caller experiences retrieval delays directly as silence.

## Prior work

Links identify the verified arXiv editions by first author and initial submission year. Venue notes follow the linked records. These are prior designs or author-reported observations. None establishes performance for RECALL.

| Reference | Contribution and relevance |
| --- | --- |
| Park et al. (2023), [Generative Agents: Interactive Simulacra of Human Behavior](https://arxiv.org/abs/2304.03442) | Combines an experience stream, retrieval, reflection and planning. Compare source episodes with summaries. |
| Packer et al. (2023), [MemGPT: Towards LLMs as Operating Systems](https://arxiv.org/abs/2310.08560) | Moves data between context and external memory. Measure the cost of each read. |
| Shinn et al. (2023), [Reflexion: Language Agents with Verbal Reinforcement Learning](https://arxiv.org/abs/2303.11366) | Reuses verbal feedback across attempts. Keep inferred lessons separate from user facts. |
| Wang et al. (2023), [Voyager: An Open-Ended Embodied Agent with Large Language Models](https://arxiv.org/abs/2305.16291) | Reuses executable skills in Minecraft. RECALL would restrict procedures to reviewed versions. |
| Xu et al. (2025, NeurIPS 2025), [A-MEM: Agentic Memory for LLM Agents](https://arxiv.org/abs/2502.12110) | Links and revises memory notes. Links also create dependencies during deletion. |
| Chhikara et al. (2025), [Mem0: Building Production-Ready AI Agents with Scalable Long-Term Memory](https://arxiv.org/abs/2504.19413) | Studies extraction and updating of salient memories and a graph variant. Count write costs too. |
| Wu et al. (2024, ICLR 2025), [LongMemEval: Benchmarking Chat Assistants on Long-Term Interactive Memory](https://arxiv.org/abs/2410.10813) | Tests updates, temporal reasoning, multi-session reasoning, extraction and abstention. Include unanswerable probes. |
| Maharana et al. (2024), [Evaluating Very Long-Term Conversational Memory of LLM Agents](https://arxiv.org/abs/2402.17753) | Introduces LoCoMo for long conversations. Vary session distance and distractors. |
| Liu et al. (2023), [Lost in the Middle: How Language Models Use Long Contexts](https://arxiv.org/abs/2307.03172) | Reports position-sensitive performance on studied tasks. Rotate evidence position at fixed length. |

## Questions and falsifiable hypotheses

| Question | Proposed test and predicted direction |
| --- | --- |
| Does structure beat raw history? | Structured lookup should improve exact slot accuracy over budgeted transcripts as distractors accumulate. |
| When do vectors help? | Similarity search should raise recall for paraphrased events more than for exact identifiers. |
| Do episodes add value to facts? | Adding episodes should improve tasks referring to a prior outcome, with a risk of stale personalization. |
| Can preferences change reliably? | Explicit validity intervals should reduce stale answers after corrections and temporary overrides. |
| Can a task resume without repeated actions? | A ledger and reconciliation should reduce duplicates after a lost acknowledgement. |
| What does retrieval cost? | Vector search may increase tail latency over keyed reads. Measure at several corpus sizes. |
| Can consolidation save context? | Summaries should reduce tokens. Check for lost exceptions and dates before accepting any saving. |
| How often does recall mislead? | Relevance filtering should lower unsupported personalization on irrelevant and empty probes. |

Use [paired trials](EVALUATION.md) with identical tools and models. Compare success and error rates alongside latency and cost, then isolate components through ablations. Synthetic travel scripts may overrepresent explicit corrections. Audio replay misses natural turn-taking, public corpora may overlap model training and mock providers cannot establish real settlement guarantees. Report these limits separately from sampling uncertainty.
