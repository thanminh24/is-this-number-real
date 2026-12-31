import type { Evidence } from "../api";
import { readTable } from "../answer/result-table";
import { plain } from "../words";
import { DATE, findPeriod, isNumberColumn, toNumber } from "./find-chart";

export type GridRow = { label: string; values: (number | null)[] };
/** Without a period, the columns are names and not dates. */
export type GridChart = { name: string; period: string | null; columns: string[]; rows: GridRow[] };
/** The edges cut the values of a group into equal shares, from lowest to highest. */
export type SpreadChart = { name: string; groups: { label: string; edges: number[] }[] };

const FEWEST_SIDES = 2;
const SHARE_NAME = /^\d+%$/;
const FEWEST_EDGES = 5;

/** Read a date or a name, then one number column for each part. */
export function findGridChart(evidence: Evidence): GridChart | null {
  const table = readTable(evidence.result);
  if (!table || table.rows.length < FEWEST_SIDES) return null;
  const places = table.columns.map((_, place) => place).filter((place) => place > 0 && isNumberColumn(table, place));
  if (places.length < FEWEST_SIDES) return null;
  const heads = table.rows.map((row) => row[0]);
  if (!heads.every((head) => DATE.test(head))) {
    const rows = table.rows.map((row) => ({ label: row[0], values: places.map((place) => toNumber(row[place])) }));
    return { name: `By ${plain(table.columns[0]).toLowerCase()}`, period: null, columns: places.map((place) => plain(table.columns[place])), rows };
  }
  const lines = [...table.rows].sort((first, second) => first[0].localeCompare(second[0]));
  const columns = lines.map((row) => row[0].slice(0, 10));
  const period = findPeriod(table.columns[0], columns);
  return {
    name: `Per ${period ?? "date"}`,
    period: period ?? "day",
    columns,
    rows: places.map((place) => ({ label: table.columns[place], values: lines.map((row) => toNumber(row[place])) })),
  };
}

/** Read a result whose columns are named 0%, 5% and so on up to 100%. */
export function findSpreadChart(evidence: Evidence): SpreadChart | null {
  const table = readTable(evidence.result);
  const names = table?.columns.slice(1) ?? [];
  if (!table || names.length < FEWEST_EDGES || !names.every((name) => SHARE_NAME.test(name))) return null;
  const groups = table.rows.map((row) => ({ label: row[0], edges: row.slice(1).map(Number) }));
  return { name: `Spread by ${plain(table.columns[0]).toLowerCase()}`, groups };
}

export const isNeverNegative = (chart: GridChart) => chart.rows.every((row) => row.values.every((value) => (value ?? 0) >= 0));
