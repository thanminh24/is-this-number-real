export function ResultText({ text }: { text: string }) {
  const lines = text.split("\n").filter((line) => !/^Evidence E\d+$/.test(line));
  const rows = lines.map((line) => line.split(" | "));
  if (rows.length < 2 || rows[0].length < 2) return <pre>{lines.join("\n")}</pre>;
  return (
    <div className="table-box" tabIndex={0} role="region" aria-label="Result">
      <table>
        <thead>
          <tr>{rows[0].map((cell, place) => <th key={place}>{cell}</th>)}</tr>
        </thead>
        <tbody>
          {rows.slice(1).map((row, index) => (
            <tr key={index}>{row.map((cell, place) => <td key={place}>{cell}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
