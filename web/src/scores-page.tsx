import { useEffect, useState } from "react";
import { describeError, load, type ScorePart } from "./api";

export function ScoresPage() {
  const [parts, setParts] = useState<ScorePart[] | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  useEffect(() => {
    load<{ parts: ScorePart[] }>("/api/scores")
      .then((scores) => setParts(scores.parts))
      .catch((error) => setProblem(describeError(error)));
  }, []);
  if (problem) return <p className="card" role="alert">{problem}</p>;
  if (!parts) return <p>Loading</p>;
  if (parts.length === 0) return <p className="card">No scores are saved yet.</p>;
  return (
    <>
      {parts.map((part) => (
        <section className="card" key={part.title}>
          <h2>{part.title}</h2>
          <div className="table-box">
            <table>
              <thead><tr><th>System</th>{part.columns.map((name) => <th key={name}>{name}</th>)}</tr></thead>
              <tbody>
                {part.rows.map((row) => (
                  <tr key={row.system}><td>{row.system}</td>{row.values.map((value, index) => <td key={index}>{value}</td>)}</tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="note">{part.note}</p>
        </section>
      ))}
    </>
  );
}
