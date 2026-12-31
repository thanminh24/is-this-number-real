export type ResultTable = { columns: string[]; rows: string[][]; notes: string[] };

export function resultLines(text: string): string[] {
  return text.split("\n").filter((line) => !/^(Evidence E\d+$|\(only the first |\(cut here)/.test(line));
}

export function readTable(text: string): ResultTable | null {
  const [head, ...lines] = resultLines(text);
  const columns = head.split(" | ");
  if (columns.length < 2 || lines.length === 0) return null;
  const isRow = (line: string) => line.split(" | ").length === columns.length;
  return {
    columns,
    rows: lines.filter(isRow).map((line) => line.split(" | ")),
    notes: lines.filter((line) => line.trim() && !isRow(line)),
  };
}
