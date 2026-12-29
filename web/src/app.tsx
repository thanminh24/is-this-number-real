import { useEffect, useState } from "react";

type Health = { status: string; agent: string; model_key_set: boolean };

const VERDICTS = [
  { name: "Business", text: "Customers, prices or the season really changed." },
  { name: "Data", text: "A job ran late, or rows are missing or doubled." },
  { name: "System", text: "A service failed, so orders were lost." },
  { name: "Not enough evidence", text: "The agent cannot tell, and says so." },
];

function useHealth(): string {
  const [text, setText] = useState("Checking server");
  useEffect(() => {
    fetch("/api/health")
      .then((reply) => {
        if (!reply.ok) throw new Error(String(reply.status));
        return reply.json() as Promise<Health>;
      })
      .then((health) =>
        setText(
          `Server ${health.status} · Model key ${health.model_key_set ? "set" : "missing"}`,
        ),
      )
      .catch(() => setText("Server not reachable"));
  }, []);
  return text;
}

export function App() {
  const status = useHealth();
  return (
    <>
      <header className="top-bar">
        <strong>Is this number real?</strong>
        <span className="chip" role="status">{status}</span>
      </header>
      <main>
        <section className="intro">
          <h1>Why did this number change?</h1>
          <p>Ask once. See the likely cause, and the proof behind it.</p>
        </section>

        <form className="card" onSubmit={(event) => event.preventDefault()}>
          <label htmlFor="question">Your question</label>
          <div className="ask-row">
            <input id="question" placeholder="Why did orders fall last week?" disabled />
            <button type="submit" disabled>Ask</button>
          </div>
          <p className="note">The agent is not built yet, so questions are switched off.</p>
        </form>

        <h2>Four possible answers</h2>
        <ul className="verdicts">
          {VERDICTS.map((verdict) => (
            <li className="card" key={verdict.name}>
              <h3>{verdict.name}</h3>
              <p>{verdict.text}</p>
            </li>
          ))}
        </ul>

        <section className="card">
          <h2>Proof</h2>
          <p>Each claim will link to the query or tool result behind it. Nothing has been run yet.</p>
        </section>
      </main>
    </>
  );
}
