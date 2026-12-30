import { useEffect, useRef } from "react";
import type { Evidence } from "../api";
import { findRankChart, findTimeChart } from "../chart/find-chart";
import { RankBars } from "../chart/rank-bars";
import { TimeBars } from "../chart/time-bars";
import { agentName, isQuery, toolName } from "../words";
import { QueryText } from "./query-text";
import { ResultText } from "./result-text";

type Props = { evidence: Evidence; asked: string | null; onShowStep: () => void };

export function Proof({ evidence, asked, onShowStep }: Props) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    box.current?.scrollIntoView({ block: "nearest" });
  }, [evidence.number]);
  const time = findTimeChart(evidence);
  const rank = time ? null : findRankChart(evidence);
  return (
    <div className="proof" ref={box}>
      <p>
        <strong>{evidence.number}</strong> {toolName(evidence.tool)} by {agentName(evidence.agent).toLowerCase()}
        <button type="button" className="link" onClick={onShowStep}>Show step</button>
      </p>
      {time && <TimeBars chart={time} asked={asked} />}
      {rank && <RankBars chart={rank} />}
      <ResultText text={evidence.result} />
      {isQuery(evidence.tool) && <QueryText request={evidence.request} />}
    </div>
  );
}
