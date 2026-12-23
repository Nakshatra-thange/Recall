import { useState } from "react";
import summary from "../../eval/runs/summary.json?raw";
import dataset from "../../eval/research-v1.jsonl?raw";
import recovery from "../../eval/runs/recovery.jsonl?raw";

const logs = import.meta.glob<string>(
  "../../eval/runs/{apple,speechless,E1,E3,E4,E5}/raw.jsonl",
  {
    query: "?raw",
    import: "default",
    eager: true,
  },
);
function lines(text: string) {
  return text
    .trim()
    .split("\n")
    .map((line) => JSON.parse(line));
}
const reports = JSON.parse(summary);
const cases = lines(dataset);
const crashes = lines(recovery);
const studies: Record<string, string> = {
  E1: "Memory · rules",
  apple: "Memory · Apple",
  E3: "Retrieval",
  E4: "History length · rules",
  speechless: "History length · Apple",
  E5: "Ablations",
  E1E2: "Temporal · rules",
  appleE2: "Temporal · Apple",
  E1E8: "Adversarial · rules",
  appleE8: "Adversarial · Apple",
};
const labels: Record<string, string> = {
  A: "Current only",
  B: "Full history",
  C: "Vector",
  D: "Hybrid",
  arrival: "Arrival order",
  all: "All active records",
  duplicates: "Keep duplicates",
  lexical: "Lexical episodes",
  unbounded: "No cap",
  noFacts: "No facts",
  noEpisodes: "No episodes",
};
const pct = (n: number, d: number) =>
  d ? Math.round((100 * n) / d) + "%" : "—";
export default function Research() {
  const [study, setStudy] = useState("E1");
  const [item, select] = useState(0);
  const run = study.replace(/E[28]$/, "");
  const stats = reports[study];
  if (!stats) return <p>Run incomplete</p>;
  const arms = Object.keys(stats);
  const cats = Object.keys(stats[arms[0]].groups).filter((c) => c !== "known");
  const trials = lines(logs["../../eval/runs/" + run + "/raw.jsonl"]).filter(
    (t) => cats.includes(t.category) || cats.includes(String(t.size)),
  );
  const trial = trials[item];
  const scenario = cases.find((c) => c.case_id === trial.case);
  return (
    <section className="study">
      <div className="line">
        <h2>Research results</h2>
        <select
          aria-label="Study"
          value={study}
          onChange={(e) => {
            setStudy(e.target.value);
            select(0);
          }}
        >
          {Object.entries(studies).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
      </div>
      <p>
        Frozen v1 · Synthetic scenarios ·{" "}
        {run === "apple" ? "3 attempts per persona" : "1 attempt per condition"}{" "}
        · Cloud voice blocked
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Strategy",
                "Exact success",
                "Evidence¹",
                "Read ms²",
                "Total p50 / p95 ms",
                "Wrong ID",
                "Unsupported ID",
              ].map((t) => (
                <th key={t}>{t}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {arms.map((a) => {
              const s = stats[a];
              return (
                <tr key={a}>
                  <th>{labels[a] || a}</th>
                  <td>
                    <meter min={0} max={s.n} value={s.success} /> {s.success}/
                    {s.n}
                  </td>
                  <td>{s.tokens.mean?.toFixed(1)}</td>
                  <td>{s.retrieval.mean?.toFixed(2)}</td>
                  <td>
                    {s.total.median} / {s.total.p95}
                  </td>
                  <td>{s.wrong}</td>
                  <td>{s.unsupported}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p>
        ¹ Mean MiniLM tokens in evidence. ² Mean retrieval including assembly.
        Latency uses completed spans.
      </p>
      <div className="panels">
        <div className="scroll">
          <h3>Success by {trial.size ? "message count" : "category"}</h3>
          <table>
            <thead>
              <tr>
                <th>Group</th>
                {arms.map((a) => (
                  <th key={a}>{a}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {cats.map((c) => (
                <tr key={c}>
                  <th>{c}</th>
                  {arms.map((a) => {
                    const v = stats[a].groups[c];
                    return (
                      <td key={a} title={v.success + "/" + v.n}>
                        {pct(v.success, v.n)}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div>
          <h3>Evidence ranking</h3>
          <table>
            <thead>
              <tr>
                <th>Arm</th>
                <th>P@1</th>
                <th>R@5</th>
                <th>MRR</th>
              </tr>
            </thead>
            <tbody>
              {arms.map((a) => {
                const q = stats[a].quality;
                return (
                  <tr key={a}>
                    <th>{a}</th>
                    <td>{q.P1}</td>
                    <td>{q.R5}</td>
                    <td>{q.MRR}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <h3>First failed check</h3>
          {arms.map((a) => (
            <p key={a}>
              <b>{a}</b>{" "}
              {Object.entries(stats[a].failures)
                .map(([k, v]) => k + " " + v)
                .join(" · ") || "None"}
            </p>
          ))}
        </div>
      </div>
      <h3>Scenario and trace</h3>
      <select
        aria-label="Trial"
        value={item}
        onChange={(e) => select(Number(e.target.value))}
      >
        {trials.map((t, i) => (
          <option key={i} value={i}>
            {t.arm} · {t.case} · {t.size || "pass " + (t.rep + 1)} ·{" "}
            {t.failure || "passed"}
          </option>
        ))}
      </select>
      <h3>{scenario.request}</h3>
      <p>
        Expected {scenario.gold.relevant.join() || "no citation"} · Retrieved{" "}
        {trial.ids?.join(", ") || "none"} · Cited{" "}
        {trial.choice || "unavailable"}
      </p>
      <details>
        <summary>Inspect evidence, labels and execution</summary>
        <pre>{JSON.stringify({ scenario, trial }, null, 2)}</pre>
      </details>
      <h3>Process recovery · seven crash points</h3>
      {["local", "checkpoint", "ledger"].map((a) => {
        const rows = crashes.filter((x) => x.arm === a);
        return (
          <details key={a}>
            <summary>
              {a} · {rows.filter((x) => x.ok).length}/{rows.length} completed ·{" "}
              {rows.reduce((v, x) => v + x.duplicates, 0)} duplicate effects
            </summary>
            <pre>{JSON.stringify(rows, null, 2)}</pre>
          </details>
        );
      })}
    </section>
  );
}
