import { readTable, resultLines } from "./result-table";
import { TableBox } from "./table-box";

export function ResultText({ text }: { text: string }) {
  const table = readTable(text);
  if (!table) return <pre>{resultLines(text).join("\n")}</pre>;
  return (
    <>
      <TableBox columns={table.columns} rows={table.rows} />
      {table.notes.length > 0 && <pre>{table.notes.join("\n")}</pre>}
    </>
  );
}
