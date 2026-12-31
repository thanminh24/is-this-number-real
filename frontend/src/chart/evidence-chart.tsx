import type { ChartKind, Evidence } from "../api";
import { findRankChart, findScatterChart, findTimeChart } from "./find-chart";
import { RankBars } from "./rank-bars";
import { ScatterPlot } from "./scatter-plot";
import { TimeBars } from "./time-bars";

type Props = { evidence: Evidence; asked: string | null; kind?: ChartKind };

/** Draw a result the way that was asked for, else as whatever fits, or nothing. */
export function EvidenceChart({ evidence, asked, kind }: Props) {
  const scatter = kind === "scatter" && findScatterChart(evidence);
  if (scatter) return <ScatterPlot chart={scatter} />;
  const time = kind !== "in_order" && findTimeChart(evidence);
  if (time) return <TimeBars chart={time} asked={asked} />;
  const rank = findRankChart(evidence, kind === "in_order");
  return rank && <RankBars chart={rank} />;
}
