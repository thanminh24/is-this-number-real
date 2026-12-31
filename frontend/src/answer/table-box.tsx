type Props = { columns: string[]; rows: string[][] };

export function TableBox({ columns, rows }: Props) {
  return (
    <div className="table-box" tabIndex={0} role="region" aria-label="Result">
      <table>
        <thead>
          <tr>{columns.map((cell, place) => <th key={place}>{cell}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row, index) => <tr key={index}>{row.map((cell, place) => <td key={place}>{cell}</td>)}</tr>)}
        </tbody>
      </table>
    </div>
  );
}
