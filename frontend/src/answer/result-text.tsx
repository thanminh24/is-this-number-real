import { readTable, resultLines } from "./result-table";

export function ResultText({ text }: { text: string }) {
  const table = readTable(text);
  if (!table) return <pre>{resultLines(text).join("\n")}</pre>;
  return (
    <>
      <div className="table-box" tabIndex={0} role="region" aria-label="Result">
        <table>
          <thead>
            <tr>{table.columns.map((cell, place) => <th key={place}>{cell}</th>)}</tr>
          </thead>
          <tbody>
            {table.rows.map((row, index) => (
              <tr key={index}>{row.map((cell, place) => <td key={place}>{cell}</td>)}</tr>
            ))}
          </tbody>
        </table>
      </div>
      {table.notes.length > 0 && <pre>{table.notes.join("\n")}</pre>}
    </>
  );
}
