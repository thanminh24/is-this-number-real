import type { OverviewGraph } from "../api";
import { heatViews, mixViews, partViews, spreadViews, type View } from "../chart/views";
import { compact, full, plain } from "../words";

/** These need the full width, because they have many columns. */
export const WIDE_SHAPES = new Set(["mix", "calendar", "spread"]);

/** Name a graph and find every view that fits it, best first. */
export function titledViews(graph: OverviewGraph, metric: string): View[] {
  switch (graph.shape) {
    case "parts":
      return partViews({ name: `${metric} by ${lower(graph.column)}`, rows: toRows(graph.rows), total: graph.total }, graph.count);
    case "mix":
      return mixViews({ ...graph, name: `${metric} by ${lower(graph.column ?? "")} per ${graph.period}`, rows: toSeries(graph.rows) });
    case "calendar":
      return heatViews({ ...graph, name: `Average day, by weekday and ${graph.period}`, rows: toSeries(graph.rows) });
    case "spread":
      return spreadViews({ name: `Daily ${lower(metric)}, by weekday`, groups: graph.rows.map(([label, edges]) => ({ label, edges })) });
    case "weekdays":
      return partViews({ name: "Average day of the week", rows: toRows(graph.rows) });
    case "steps":
      return partViews({ name: "Number of days by daily total", rows: graph.rows.map(([low, high, days]) => ({ label: `${compact(low)} to ${compact(high)}`, value: days })) });
  }
}

export function noteOf(graph: OverviewGraph): string | null {
  if (graph.shape === "parts" && graph.count > graph.rows.length) return `The largest ${graph.rows.length} of ${full(graph.count)}`;
  if (graph.shape === "mix") return `The first and the last ${graph.period} may not be whole.`;
  return null;
}

const lower = (name: string) => plain(name).toLowerCase();
const toRows = (pairs: [string, number][]) => pairs.map(([label, value]) => ({ label, value }));
const toSeries = (rows: [string, (number | null)[]][]) => rows.map(([label, values]) => ({ label, values }));
