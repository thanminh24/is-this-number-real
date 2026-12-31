import type { ChartKind, Evidence } from "../api";
import { describeExploration, plain } from "../words";
import { findRankChart, findScatterChart, findTimeChart } from "./find-chart";
import { findGridChart, findSpreadChart } from "./find-grid";
import { Graph } from "./graph";
import { heatViews, mixViews, partViews, spreadViews, timeViews, type View } from "./views";

type Props = { evidence: Evidence; asked: string | null; kind?: ChartKind };

/** Draw a result the way that was asked for, else as whatever fits, or nothing. */
export function EvidenceChart({ evidence, asked, kind }: Props) {
  const views = viewsOf(evidence, kind) ?? viewsThatFit(evidence, asked, kind === "in_order");
  return <Graph views={evidence.tool === "explore_data" ? views.map((view) => nameView(view, evidence)) : views} />;
}

/** Say what was looked over, because its columns do not say it. */
function nameView(view: View, evidence: Evidence): View {
  if (["bars", "line", "scatter"].includes(view.kind)) return view;
  const name = plain(describeExploration(evidence.request));
  return { ...view, chart: { ...view.chart, name } } as View;
}

/** The views of one kind, or null when the result does not suit it. */
function viewsOf(evidence: Evidence, kind?: ChartKind): View[] | null {
  if (kind === "scatter") {
    const chart = findScatterChart(evidence);
    return chart && [{ kind: "scatter", chart }];
  }
  if (kind === "mix" || kind === "heatmap") {
    const chart = findGridChart(evidence);
    return chart && (kind === "mix" && chart.period ? mixViews(chart) : heatViews(chart));
  }
  if (kind === "share") {
    const chart = findRankChart(evidence);
    return chart && partViews(chart, chart.total == null ? undefined : 0);
  }
  return null;
}

function viewsThatFit(evidence: Evidence, asked: string | null, isInOrder: boolean): View[] {
  const spread = findSpreadChart(evidence);
  if (spread) return spreadViews(spread);
  const time = !isInOrder && findTimeChart(evidence);
  if (time) return timeViews(time, asked);
  const rank = findRankChart(evidence, isInOrder);
  return rank ? partViews(rank, Infinity) : [];
}
