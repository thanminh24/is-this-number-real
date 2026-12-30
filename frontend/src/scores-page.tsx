import type { ScorePart } from "./api";
import { useScores } from "./desk/use-runs";

export function ScoresPage() {
  const scores = useScores<{ parts: ScorePart[] }>();
  return (
    <main className="scores">
      <h1>Scores</h1>
      {scores?.problem && <p role="alert" className="problem">{scores.problem}</p>}
      {!scores && <p className="muted">Loading</p>}
      {scores?.value?.parts.length === 0 && (
        <p className="muted">No scores are saved yet. They appear here after the tests have run.</p>
      )}
      {scores?.value?.parts.map((part) => <ScoreTable key={part.title} part={part} />)}
    </main>
  );
}

function ScoreTable({ part }: { part: ScorePart }) {
  return (
    <section>
      <h2>{part.title}</h2>
      <div className="table-box" tabIndex={0} role="region" aria-label={part.title}>
        <table>
          <thead>
            <tr><th>System</th>{part.columns.map((name) => <th key={name}>{name}</th>)}</tr>
          </thead>
          <tbody>
            {part.rows.map((row) => (
              <tr key={row.system}>
                <td>{row.system}</td>
                {row.values.map((value, place) => <td key={place}>{value}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted">{part.note}</p>
    </section>
  );
}
