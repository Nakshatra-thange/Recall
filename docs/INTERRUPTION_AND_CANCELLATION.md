# What happens when the caller interrupts

When LiveKit reports speaking, the worker advances Bridge.generation and interrupts the current speech handle. A response must still match the session generation at delivery. The TTS node checks each frame. An interrupted proposal never becomes eligible through the worker's playout callback. SDK and client buffering can still affect when sound physically stops.

| Operation | Behavior |
| --- | --- |
| Audio | Stop current LiveKit speech. Reject obsolete frames and future output after disconnect. |
| Response generation | Cancel the outstanding rendering await and discard old output. An already running synchronous model thread can finish within its own timeout. |
| Graph and read-only tool | Allow accepted work to settle under the per-call lock. A later correction runs against consistent slots, clears old results and searches again. |
| Preference write | Await the write and preserve the result even if speech goes away. |
| Approval interrupt | Business state survives disconnect. Resume requires the authorized task and re-presentation of the current terms. |
| Dispatched action | Shield the accepted operation from media cancellation. A process crash or deadline leaves the ledger available for reconciliation. Never infer failure from silence. |

Only the exact approval sentence is accepted. The live worker requires an additional cached Whisper transcription agreeing on the phrase, segment average log probability above -0.35 and no-speech probability below 0.2. These thresholds are heuristics, not calibrated confidence. Sarvam language confidence is not treated as word accuracy. If the verifier is absent or times out, use the explicit typed control. A question, partial, bare yes or low-confidence final cannot approve a proposal. A changed quote needs a new decision. No real action exists.

Duplicate protection is per stable ID per call. Re-issued text with different IDs is not guaranteed to deduplicate. The action ledger independently protects the same logical reservation. Barge-in never implies business cancellation. The UI can reject a pending simulated proposal. Use the authorized Phase 3 console for manual reconciliation.

Tests cover a suspended read-only search, stale response generation, playback cut after one synthetic frame, disconnect during receipt settlement, and an unknown outcome that remains held with one attempt. These cannot establish acoustic echo handling, network jitter tolerance or client playback latency.
