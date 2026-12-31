import type { Claim, Evidence } from "../api";
import { readTable, type ResultTable } from "../answer/result-table";
import { plain } from "../words";

export type Point = { date: string; value: number };
export type TimeChart = { evidence: string; name: string; isWeekly: boolean; period: string | null; points: Point[] };
export type ScatterChart = { xName: string; yName: string; dots: { label: string; x: number; y: number }[] };
/** The total is known only when the rows are shares of one whole. */
export type RankChart = { name: string; rows: { label: string; value: number }[]; total?: number | null };

/** The name under which the program joins the parts that it does not list. */
export const OTHERS = "All others";

export const DATE = /^\d{4}-\d{2}-\d{2}/;
const NOT_A_MEASURE = /prev|before|change|diff|expected|finished|_no$|_id$|rank|share|percent/i;
const ROW_COUNT = /count|rows|lines/i;
const NOT_A_SHARE = /avg|average|mean|median|rate|price|per_/i;
const DAY = 86_400_000;
const PERIODS = [
  { name: "week", from: 7, to: 7 },
  { name: "year", from: 365, to: 366 },
  { name: "quarter", from: 90, to: 92 },
  { name: "month", from: 28, to: 31 },
  { name: "day", from: 1, to: 1 },
];
const FEWEST_POINTS = 2;
const FEWEST_ROWS = 3;
const MOST_ROWS = 10;

function isNumber(cell: string): boolean {
  return cell.trim() !== "" && Number.isFinite(Number(cell));
}

export const toNumber = (cell: string) => (isNumber(cell) ? Number(cell) : null);

export function isNumberColumn(table: ResultTable, place: number): boolean {
  const cells = table.rows.map((row) => row[place]).filter((cell) => cell !== "None" && cell !== "");
  return cells.length > 0 && cells.every(isNumber);
}

function findMeasure(table: ResultTable): number {
  const places = table.columns
    .map((_, place) => place)
    .filter((place) => isNumberColumn(table, place) && !NOT_A_MEASURE.test(table.columns[place]));
  return places.find((place) => !ROW_COUNT.test(table.columns[place])) ?? places[0] ?? -1;
}

export function findTimeChart(evidence: Evidence): TimeChart | null {
  const table = readTable(evidence.result);
  if (!table || table.rows.length < FEWEST_POINTS) return null;
  const measure = findMeasure(table);
  const dates = table.rows.map((row) => row[0]);
  const isOnePerDate = new Set(dates).size === dates.length;
  if (measure < 1 || !isOnePerDate || !dates.every((date) => DATE.test(date))) return null;
  const points = table.rows
    .filter((row) => isNumber(row[measure]))
    .map((row) => ({ date: row[0].slice(0, 10), value: Number(row[measure]) }))
    .sort((first, second) => first.date.localeCompare(second.date));
  const isWeekly = /week/i.test(table.columns[0]);
  return {
    evidence: evidence.number,
    name: plain(table.columns[measure]),
    isWeekly,
    period: isWeekly ? "week" : findPeriod(table.columns[0], points.map((point) => point.date)),
    points,
  };
}

/** The column name says it, or else the shortest gap between two dates. */
export function findPeriod(column: string, dates: string[]): string | null {
  const named = PERIODS.find((period) => new RegExp(period.name, "i").test(column));
  if (named) return named.name;
  const gaps = dates.slice(1).map((date, place) => (Date.parse(date) - Date.parse(dates[place])) / DAY);
  const shortest = Math.min(...gaps);
  return PERIODS.find(({ from, to }) => shortest >= from && shortest <= to)?.name ?? null;
}

/** The largest first, or in the order of the result, as weekdays need. */
export function findRankChart(evidence: Evidence, isInOrder = false): RankChart | null {
  const table = readTable(evidence.result);
  if (!table || table.rows.length < FEWEST_ROWS) return null;
  const measure = findMeasure(table);
  const label = table.columns.findIndex((name, place) => {
    const isPlainText = !isNumberColumn(table, place) && !DATE.test(table.rows[0][place]);
    return isPlainText && !/_no$|_id$/.test(name);
  });
  if (measure < 0 || label < 0 || table.rows.some((row) => DATE.test(row[0]))) return null;
  const rows = table.rows
    .filter((row) => isNumber(row[measure]))
    .map((row) => ({ label: row[label], value: Number(row[measure]) }));
  const name = plain(table.columns[measure]);
  if (isInOrder) return { name, rows };
  const named = rows.filter((row) => row.label !== OTHERS);
  named.sort((first, second) => Math.abs(second.value) - Math.abs(first.value));
  const isWhole = !isCut(evidence) && rows.every((row) => row.value >= 0) && !NOT_A_SHARE.test(table.columns[measure]);
  const total = isWhole ? rows.reduce((sum, row) => sum + row.value, 0) : null;
  return { name, rows: named.slice(0, MOST_ROWS), total };
}

/** A query for the ten largest leaves the rest out, so it shows no whole. */
function isCut(evidence: Evidence): boolean {
  return /\blimit\s+\d/i.test(String(evidence.request?.query ?? "")) || evidence.result.includes("(only the first ");
}

/** The first two columns that hold only numbers, one dot for each row. */
export function findScatterChart(evidence: Evidence): ScatterChart | null {
  const table = readTable(evidence.result);
  if (!table || table.rows.length < FEWEST_ROWS) return null;
  const numbers = table.columns.map((_, place) => place).filter((place) => isNumberColumn(table, place));
  if (numbers.length < 2) return null;
  const [x, y] = numbers;
  const dots = table.rows
    .filter((row) => isNumber(row[x]) && isNumber(row[y]))
    .map((row) => ({ label: row[0], x: Number(row[x]), y: Number(row[y]) }));
  return { xName: plain(table.columns[x]), yName: plain(table.columns[y]), dots };
}

/** Prefer a weekly result that a claim names, then the longest one. */
export function chooseMainChart(claims: Claim[], evidence: Evidence[], asked: string | null): TimeChart | null {
  const cited = new Set(claims.flatMap((claim) => claim.evidence));
  const rank = (chart: TimeChart) =>
    (hasDate(chart, asked) ? 400 : 0) + (chart.isWeekly ? 200 : 0) + (cited.has(chart.evidence) ? 100 : 0) + chart.points.length;
  const charts = evidence
    .map(findTimeChart)
    .filter((chart) => chart !== null)
    .filter((chart) => cited.has(chart.evidence) || hasDate(chart, asked));
  return charts.sort((first, second) => rank(second) - rank(first))[0] ?? null;
}

const hasDate = (chart: TimeChart, date: string | null) => chart.points.some((point) => point.date === date);

const ASKED_DAY = /(\d{1,2}) (January|February|March|April|May|June|July|August|September|October|November|December) (\d{4})/;

/** The day named in the question, such as "Monday 17 November 2025". */
export function findAskedDay(question: string): string | null {
  const found = ASKED_DAY.exec(question);
  if (!found) return null;
  const day = new Date(`${found[1]} ${found[2]} ${found[3]} UTC`);
  return Number.isNaN(day.getTime()) ? null : day.toISOString().slice(0, 10);
}

export function isAsked(chart: TimeChart, date: string, asked: string | null): boolean {
  if (!asked) return false;
  if (chart.isWeekly) return date === asked;
  const days = (Date.parse(date) - Date.parse(asked)) / DAY;
  return days >= 0 && days < 7;
}
