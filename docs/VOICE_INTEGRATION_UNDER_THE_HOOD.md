# From a microphone to a verified reply

```mermaid
sequenceDiagram
 participant UI as React
 participant LK as LiveKit
 participant V as Voice
 participant B as Bridge
 participant G as LangGraph
 participant DB as PostgreSQL
 UI->>LK: Join with room-scoped token and publish mic
 LK->>V: Participant audio and VAD events
 V-->>UI: Interim transcript
 V->>B: Completed text and stable turn key
 B->>G: Agent.turn or Service.call
 G->>DB: Read relevant facts or workflow head
 DB-->>G: Scoped evidence
 G->>G: Validate, route, run allowed tools
 G->>DB: Save supported updates or durable checkpoint
 G-->>B: Verified response or proposal
 B-->>UI: Authorized inspection event
 V->>LK: Session speech and streamed TTS frames
 LK-->>UI: Participant playback
```

This is the implemented live path. Cloud transport remains untested. Paths below are relative to src/recall.

1. voice/server.py api issues a signed grant. voice/worker.py entry binds the participant to one synthetic account. Room ID scopes transport. Participant identity scopes the connected peer. Neither a display name nor a transcript supplies the persistent owner.
2. Voice.stt_node delegates recognition to LiveKit. The optional secondary verifier retains at most ten seconds of mono 16 kHz PCM in process. Transcript events update the interface only. Voice.on_user_turn_completed captures the final message and turn key. Provider item IDs are preferred, with LiveKit message IDs as fallback. No recognition partial authorizes a tool.
3. Bridge.final deduplicates IDs within the session. Bridge.process serializes graph work. The voice session and ordinary conversation thread each get distinct random IDs. The backend issues request IDs. A workflow registry resolves a separate durable thread and action identity across calls.
4. For a normal search, Agent.turn calls Memory.prepare, joins semantic and episodic retrieval, then invokes the original travel graph. Its update stream supplies the trace. Memory storage and synchronous model calls run off the media event loop. The short mock parser runs inline. The compound Pune/evening statement becomes two explicit validated preference turns. They are separately committed. A partial write can survive a failure, which the bridge reports. Successful search episodes are awaited before reply.
5. For a reservation, Service.call runs the Phase 3 graph. Continue discovers only owned tasks. Several pending workflows require a numbered choice. Selection yields the exact proposal. The worker marks a proposal presented only after uninterrupted server playout. A fresh approval re-reads the proposal and interrupt and compares the full object including its fingerprint before passing its ID to the backend. The backend independently validates ownership, deadline and price.
6. Voice.reply sends only the spoken response to session.say. The React data channel receives separate inspection data. Voice.tts_node streams valid audio frames and suppresses stale output. Server playout completion does not prove the listener heard the audio.
7. Text requests use the same bridge. The disconnected-room fallback presents the response on the HTTP path. Development tokens and in-process turn IDs do not survive process loss. The durable workflow and action ledger do.

The separate PCM harness in voice/pipeline.py supplies replaceable detector, endpoint, recognizer and synthesizer interfaces for controlled offline failures. It does not exercise LiveKit network transport.
