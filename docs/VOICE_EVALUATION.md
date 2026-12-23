# Phase 4 evidence

## Regression and deterministic verification

The clean baseline was 59da09c. All 80 earlier tests passed against PostgreSQL before edits. The native environment ran 99 tests with no skips. Phase 1 turn records, Phase 2 split counts and Phase 3 metrics matched their saved results, excluding timing. See [voice tests](../tests/integration/test_voice.py).

[Voice fixtures v1](../eval/voice-v1.json) label nine scenarios across 19 turns. One tone maps to a supplied transcript in each fixture. This checks event flow without measuring recognition. It includes two fixed Hindi-English phrases, one barge-in and two reservation paths. No human recordings or background-noise corpus were used. [Recorded counts](../eval/voice-results.json) were reproduced on a separate run.

| Test | Observed |
| --- | ---: |
| Expected task outcome | 9/9 |
| Labeled slots | 11/11 |
| Correction and interruption | 1/1 each |
| Cross-call preference recall | 1/1 |
| Resume and approve | 1/1 |
| False approval on ambiguous probe | 0/1 |

PostgreSQL tests verified two preference records in the second call, a temporary morning override without changing the evening fact, a permanent correction and prior-trip retrieval. A new call without destination or date still needs clarification. Tests reject uncertain and interrogative approvals, foreign discovery and stale prices. Disconnect during settlement produced one attempt and a verified simulated reference. Unknown outcomes stayed on hold.

## Separate provider checks

- macOS say generated three English utterances. faster-whisper 1.2.1 ran Systran/faster-whisper-base revision ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66 locally on CPU int8. The graph replies were synthesized back to WAV. [Transcripts](../eval/speech-results.jsonl) contain four edits across 20 reference words, 20% WER with case and outer punctuation normalized. Pune and Goa were misrecognized and the graph requested clarification. Delhi to Mumbai returned simulated options. The preference was saved in RAM. Silero detected both speech boundaries separately on synthetic audio.
- The [embedding smoke](../eval/local_models.py) used cached sentence-transformers/all-MiniLM-L6-v2 revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41, mean pooling and normalization. A warmed batch of three took 27.252 ms over loopback and returned 384 dimensions. For “a plane departing after sunset”, pgvector cosine similarity was 0.678 for “an evening flight” and 0.148 for “a recipe for cake”. One probe cannot establish general quality. The scoped reindex test verified incompatible rows received zero vector score.
- Apple SystemLanguageModel.default on macOS 26.2, build 25C56, ran locally with guided decoding. A separate model weights revision was unavailable. The [four development cases](../eval/llm-dev-v1.json) measure exact patch or preference matches. [Initial](../eval/llm-initial.jsonl) and [revised prompt](../eval/llm-unconstrained.jsonl) runs matched 2/4 and 1/4. Unsupported dates and inferred fields prompted an evidence-constrained schema. The [final run](../eval/llm-results.jsonl) matched 4/4 on those same cases. No held-out claim. The OpenAI-compatible transport was tested with mocked HTTP only.
- The LiveKit SDK imported, worker CLI loaded, and local JWT grants and room identity binding were verified. The React browser smoke connected, filled a trip, changed the destination, opened its trace and disconnected. LiveKit Cloud, microphone, remote playout, real-time Sarvam streaming, optional multilingual detector and acoustic spoken approvals remain unverified. No provider credentials were configured. Controlled approvals inject confidence. The browser test exercised text.
- No new pretrained weights were fetched. The local speech decoder used PCM arrays after the installed PyAV decoder rejected a faster-whisper argument. Native CPU execution was required for model checks.

See [commands](../README.md) and [stage timing](VOICE_LATENCY.md). Real-room testing remains necessary before making human conversational or reliability claims.
