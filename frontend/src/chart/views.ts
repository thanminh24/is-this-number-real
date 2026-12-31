import type { RankChart, ScatterChart, TimeChart } from "./find-chart";
import { isNeverNegative, type GridChart, type SpreadChart } from "./find-grid";
import { hasColours } from "./series";

type TimeView = { kind: "bars" | "line"; chart: TimeChart; asked: string | null; odd?: Set<string> };
type GridView = { kind: "stacked" | "lines" | "heatmap" | "table"; chart: GridChart };
/** One way to draw a result. A result usually has several that fit. */
export type View =
  | TimeView
  | GridView
  | { kind: "ranking" | "donut"; chart: RankChart }
  | { kind: "violin" | "box"; chart: SpreadChart }
  | { kind: "scatter"; chart: ScatterChart };
export type ViewKind = View["kind"];

export const VIEW_NAMES: Record<ViewKind, string> = {
  bars: "Bars",
  line: "Line",
  ranking: "Bars",
  donut: "Donut",
  stacked: "Stacked bars",
  lines: "Lines",
  heatmap: "Heatmap",
  table: "Table",
  violin: "Violin",
  box: "Box",
  scatter: "Dots",
};
const MOST_CLEAR_BARS = 90;
const MOST_BARS = 180;
const MOST_CLEAR_SLICES = 6;
const FEWEST_SLICES = 2;
const LARGEST = 5;
const MOST_OF_IT = 0.5;

/** Bars, or a line first when there are many points. */
export function timeViews(chart: TimeChart, asked: string | null, odd?: Set<string>): TimeView[] {
  const bars: TimeView = { kind: "bars", chart, asked, odd };
  const line: TimeView = { kind: "line", chart, asked, odd };
  if (chart.points.length > MOST_BARS) return [line];
  return chart.points.length > MOST_CLEAR_BARS ? [line, bars] : [bars, line];
}

/** Bars, and a donut only for shares of one whole. It comes first when a few parts say most. */
export function partViews(chart: RankChart, count = chart.rows.length): View[] {
  const bars: View = { kind: "ranking", chart };
  if (chart.total == null || chart.total <= 0 || chart.rows.length < FEWEST_SLICES) return [bars];
  const donut: View = { kind: "donut", chart };
  const largest = chart.rows.slice(0, LARGEST).reduce((sum, row) => sum + row.value, 0);
  const isClear = count <= MOST_CLEAR_SLICES || largest / chart.total >= MOST_OF_IT;
  return isClear ? [donut, bars] : [bars, donut];
}

/** Stacks only for parts of one whole. */
export function mixViews(chart: GridChart): View[] {
  const others: View[] = [{ kind: "lines", chart }, { kind: "heatmap", chart }, { kind: "table", chart }];
  return isNeverNegative(chart) ? [{ kind: "stacked", chart }, ...others] : others;
}

export function heatViews(chart: GridChart): View[] {
  const views: View[] = [{ kind: "heatmap", chart }, { kind: "table", chart }];
  return chart.period && hasColours(chart.rows) ? [...views, { kind: "lines", chart }] : views;
}

export function spreadViews(chart: SpreadChart): View[] {
  return [{ kind: "violin", chart }, { kind: "box", chart }];
}
