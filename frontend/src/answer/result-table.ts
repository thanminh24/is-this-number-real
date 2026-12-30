export type ResultTable = { columns: string[]; rows: string[][] };

export function resultLines(text: string): string[] {
  return text.split("\n").filter((line) => !/^(Evidence E\d+$|\(only the first |\(cut here|NOTE:)/.test(line));
}

export function readTable(text: string): ResultTable | null {
  const [columns, ...rows] = resultLines(text).map((line) => line.split(" | "));
  if (columns.length < 2 || rows.length === 0) return null;
  return { columns, rows: rows.filter((row) => row.length === columns.length) };
}
