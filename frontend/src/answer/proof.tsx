import { useState } from "react";
import type { Evidence } from "../api";
import { findRankChart, findTimeChart } from "../chart/find-chart";
import { RankBars } from "../chart/rank-bars";
import { TimeBars } from "../chart/time-bars";
import { agentName } from "../words";
import { ResultText } from "./result-text";

type Props = { results: Evidence[]; asked: string | null; onShowStep: (number: string) => void };

/** One result at a time, however many the agent named. */
export function Proof({ results, asked, onShowStep }: Props) {
  const [place, setPlace] = useState(0);
  const evidence = results[place];
  if (!evidence) return <p className="muted">This result was not saved.</p>;
  const time = findTimeChart(evidence);
  const rank = time ? null : findRankChart(evidence);
  return (
    <div className="proof">
      <div className="proof-head">
        <span className="muted">Found by the {agentName(evidence.agent).toLowerCase()}</span>
        <button type="button" className="link" onClick={() => onShowStep(evidence.number)}>See the step</button>
        {results.length > 1 && (
          <span className="proof-pages">
            <button type="button" aria-label="Previous result" disabled={place === 0} onClick={() => setPlace(place - 1)}>Back</button>
            <span className="numbers">{place + 1} of {results.length}</span>
            <button type="button" aria-label="Next result" disabled={place === results.length - 1} onClick={() => setPlace(place + 1)}>Next</button>
          </span>
        )}
      </div>
      {time && <TimeBars chart={time} asked={asked} />}
      {rank && <RankBars chart={rank} />}
      <ResultText text={evidence.result} />
    </div>
  );
}
