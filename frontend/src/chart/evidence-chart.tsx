import type { Evidence } from "../api";
import { findRankChart, findTimeChart } from "./find-chart";
import { RankBars } from "./rank-bars";
import { TimeBars } from "./time-bars";

/** Draw a result as bars over time or as a ranking, or nothing when neither fits. */
export function EvidenceChart({ evidence, asked }: { evidence: Evidence; asked: string | null }) {
  const time = findTimeChart(evidence);
  if (time) return <TimeBars chart={time} asked={asked} />;
  const rank = findRankChart(evidence);
  return rank && <RankBars chart={rank} />;
}
