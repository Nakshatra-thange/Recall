import { lazy, Suspense } from "react";
const Research = lazy(() => import("./Research"));
import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  LiveKitRoom,
  RoomAudioRenderer,
  TrackToggle,
  useRoomContext,
} from "@livekit/components-react";
import { Room, RoomEvent, Track, ParticipantKind } from "livekit-client";
import "./style.css";

type EventData = {
  turn?: string;
  input?: string;
  response?: string;
  state?: string;
  partial?: string;
  trip?: Record<string, string>;
  memory?: { slot: string; content: string }[];
  proposal?: { arguments: Record<string, string>; expires: string };
  workflow?: string;
  latency?: Record<string, number>;
  trace?: { node: string; status: string; duration_ms?: number }[];
};
type Join = { url: string; token: string };
async function post(action: string, session = "", text = "") {
  const response = await fetch("/api/" + action, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session, text, turn: crypto.randomUUID() }),
  });
  const data = await response.json();
  if (!response.ok)
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : "Session unavailable. Reconnect to retry.",
    );
  return data;
}

function Channel({
  event,
  room,
}: {
  event: (d: EventData) => void;
  room: (r: Room) => void;
}) {
  const r = useRoomContext();
  useEffect(() => {
    room(r);
    const receive = (
      ...args: Parameters<Parameters<typeof r.on<RoomEvent.DataReceived>>[1]>
    ) => {
      const [bytes, sender, , topic] = args;
      if (topic === "recall" && sender?.kind === ParticipantKind.AGENT)
        event(JSON.parse(new TextDecoder().decode(bytes)));
    };
    r.on(RoomEvent.DataReceived, receive);
    return () => {
      r.off(RoomEvent.DataReceived, receive);
    };
  }, [r, event, room]);
  return (
    <>
      <RoomAudioRenderer />
      <TrackToggle source={Track.Source.Microphone} />
    </>
  );
}
function App() {
  const [research, setResearch] = useState(false);
  const [session, setSession] = useState(""),
    [voice, setVoice] = useState<Join>(),
    [status, state] = useState("offline"),
    [text, type] = useState(""),
    [history, update] = useState<EventData[]>([]),
    [partial, setPartial] = useState(""),
    [error, warn] = useState(""),
    [persistent, persist] = useState(false);
  const room = useRef<Room | null>(null),
    end = useRef<HTMLDivElement>(null),
    current = useRef("");
  const last = history.at(-1),
    trip = last?.trip,
    proposal = last?.proposal;
  function event(d: EventData) {
    if (d.state) state(d.state);
    if (d.partial !== undefined) setPartial(d.partial);
    if (d.turn) {
      setPartial("");
      update((h) =>
        h.some((t) => t.turn === d.turn)
          ? h.map((t) => (t.turn === d.turn ? d : t))
          : [...h, d],
      );
    }
  }
  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest" });
  }, [history]);
  useEffect(() => {
    const close = () => {
      if (current.current)
        navigator.sendBeacon(
          "/api/disconnect",
          new Blob([JSON.stringify({ session: current.current })], {
            type: "application/json",
          }),
        );
    };
    window.addEventListener("pagehide", close);
    return () => window.removeEventListener("pagehide", close);
  }, []);
  async function connect() {
    warn("");
    try {
      if (session) {
        setVoice(undefined);
        room.current = null;
        current.current = "";
        state("offline");
        setSession("");
        update([]);
        setPartial("");
        await post("disconnect", session);
      } else {
        const data = await post("connect");
        current.current = data.session;
        setSession(data.session);
        persist(data.persistent);
        state("ready");
      }
    } catch (e) {
      warn(String(e));
    }
  }
  async function send(line: string) {
    if (!session || !line.trim()) return;
    type("");
    state("thinking");
    warn("");
    try {
      if (voice && room.current) {
        await room.current.localParticipant.publishData(
          new TextEncoder().encode(
            JSON.stringify({ turn: crypto.randomUUID(), text: line }),
          ),
          { topic: "recall-text", reliable: true },
        );
        return;
      }
      const data = await post("turn", session, line);
      if (session === current.current) {
        event(data);
        state("ready");
      }
    } catch (e) {
      warn(String(e));
      state("ready");
    }
  }
  return (
    <main>
      <header>
        <strong>
          <span>◈</span> RECALL
        </strong>
        <small>TRAVEL LAB</small>
        <div className="space" />
        <span className={"dot " + status} />
        {status}
        <button onClick={connect}>{session ? "Disconnect" : "Connect"}</button>
      </header>
      <details
        className="research"
        onToggle={(e) => setResearch(e.currentTarget.open)}
      >
        <summary>Research evaluation</summary>
        {research && (
          <Suspense fallback="Loading recorded runs…">
            <Research />
          </Suspense>
        )}
      </details>
      <section className="lead">
        <div>
          <h1>Travel session</h1>
          <p>Simulated inventory only. No real bookings or payments.</p>
        </div>
        {session && (
          <div>
            {voice ? (
              <LiveKitRoom
                token={voice.token}
                serverUrl={voice.url}
                audio
                video={false}
                onConnected={() => state("listening")}
                onDisconnected={() => {
                  room.current = null;
                  setVoice(undefined);
                  state("ready");
                }}
                onError={(e) => warn(e.message)}
              >
                <Channel event={event} room={(r) => (room.current = r)} />
              </LiveKitRoom>
            ) : (
              <button
                onClick={async () => {
                  try {
                    setVoice(await post("voice", session));
                    update([]);
                    state("connecting");
                  } catch (e) {
                    warn(String(e));
                  }
                }}
              >
                Enable microphone
              </button>
            )}
          </div>
        )}
      </section>
      {error && <p role="alert">{error}</p>}
      <div className="layout">
        <article>
          <h2>
            Conversation{" "}
            <small>
              {session ? (persistent ? "POSTGRES" : "LOCAL") : "DISCONNECTED"}
            </small>
          </h2>
          <div className="chat">
            {!history.length && (
              <div className="empty">
                <div className="wave">
                  {[9, 24, 40, 18, 58, 76, 35, 54, 23, 38, 16, 9].map(
                    (h, i) => (
                      <i key={i} style={{ height: h }} />
                    ),
                  )}
                </div>
                <h3>
                  {session
                    ? "Where would you like to go?"
                    : "Start a conversation"}
                </h3>
                <p>
                  {session
                    ? "Try a search, save a preference or continue a task."
                    : "Connect to use text. Enable your microphone for voice."}
                </p>
              </div>
            )}
            {history.map((d) => (
              <div key={d.turn}>
                <div className="bubble user">{d.input}</div>
                <div className="bubble">{d.response}</div>
              </div>
            ))}
            {partial && <p>{partial}</p>}
            <div ref={end} />
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void send(text);
            }}
          >
            <input
              aria-label="Message"
              maxLength={1000}
              disabled={!session}
              value={text}
              onChange={(e) => type(e.target.value)}
              placeholder="Type a travel request…"
            />
            <button disabled={!session || !text.trim()}>Send ↑</button>
          </form>
        </article>
        <aside>
          <section>
            <h2>Current trip</h2>
            {["origin", "destination", "travel_date", "departure", "mode"].map(
              (k) => (
                <div className="line" key={k}>
                  {k.replace("_", " ")}
                  <b>{trip?.[k] || "—"}</b>
                </div>
              ),
            )}
          </section>
          <section>
            <h2>Workflow</h2>
            {last?.workflow || "No active proposal"}
            {proposal?.arguments && (
              <>
                <p>
                  {proposal.arguments.itinerary} · {proposal.arguments.price}{" "}
                  {proposal.arguments.currency} ·{" "}
                  {proposal.arguments.passengers} passenger(s)
                </p>
                <p>Expires {new Date(proposal.expires).toLocaleTimeString()}</p>
                <button
                  onClick={() =>
                    void send("I approve this simulated reservation")
                  }
                >
                  Approve simulation
                </button>{" "}
                <button
                  onClick={() =>
                    void send("I reject this simulated reservation")
                  }
                >
                  Reject
                </button>
              </>
            )}
          </section>
          <details open>
            <summary>Retrieved memory</summary>
            {last?.memory?.length ? (
              last.memory.map((m, i) => (
                <p key={i}>
                  {m.slot} · {m.content}
                </p>
              ))
            ) : (
              <p>No evidence used</p>
            )}
          </details>
          <details>
            <summary>Latency · ms</summary>
            {Object.entries(last?.latency || {}).map(([k, v]) => (
              <div className="line" key={k}>
                {k.replaceAll("_", " ")}
                <b>{v.toFixed(1)}</b>
              </div>
            ))}
          </details>
          <details>
            <summary>Execution trace</summary>
            {last?.trace?.map((row, i) => (
              <div className="line" key={i}>
                {row.node}
                <b>{row.duration_ms ?? row.status}</b>
              </div>
            ))}
          </details>
        </aside>
      </div>
    </main>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
