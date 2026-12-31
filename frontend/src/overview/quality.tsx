import type { Overview } from "../api";
import { countOf, dayName, full, plain } from "../words";

/** What may be wrong with the data itself. */
export function Quality({ quality, rows }: { quality: Overview["quality"]; rows: number }) {
  const empty = Object.entries(quality.empty).sort((first, second) => second[1] - first[1]);
  return (
    <section>
      <h2>Can the data be trusted?</h2>
      <ul className="quality">
        <li>
          <strong>Empty cells</strong>
          {empty.length === 0 ? <span>None</span> : (
            <span>{empty.map(([name, count]) => `${plain(name)}: ${full(count)} (${share(count, rows)})`).join(", ")}</span>
          )}
        </li>
        <li><strong>Repeated rows</strong><span>{describeCopies(quality.copies)}</span></li>
        <li>
          <strong>Days with far fewer or more rows than usual</strong>
          <span>
            {countOf(quality.odd_day_count, "day", "days")}. Holidays look like this too.
            {quality.odd_days.length > 0 && (
              <details>
                <summary>Show the latest {quality.odd_days.length}</summary>
                <ul>
                  {[...quality.odd_days].reverse().map((day) => (
                    <li key={day.day}>{dayName(day.day)}: {full(day.rows)} rows, usually {full(Math.round(day.usual_rows))}</li>
                  ))}
                </ul>
              </details>
            )}
          </span>
        </li>
      </ul>
    </section>
  );
}

function describeCopies(copies: number | null): string {
  if (copies === null) return "Not checked, because the table is too large";
  return copies === 0 ? "None" : `${full(copies)}, each the same as another row in every column`;
}

function share(count: number, rows: number): string {
  const part = (count / rows) * 100;
  return part < 0.1 ? "less than 0.1%" : `${part.toFixed(1)}%`;
}
