import { useState, type ComponentProps } from "react";
import type { Report } from "../api";
import { chooseMainChart } from "../chart/find-chart";
import { TimeBars } from "../chart/time-bars";
import { causeName, verdictName } from "../words";
import { ClaimList } from "./claim-list";

const LONG_TEXT = 150;

type Props = { report: Report } & Omit<ComponentProps<typeof ClaimList>, "claims">;

export function AnswerView({ report, ...proof }: Props) {
  if (report.error) {
    return <><h2 className="verdict" data-verdict="none">No answer</h2><p>The agent stopped before it had a usable answer.</p></>;
  }
  const chart = chooseMainChart(report.claims ?? [], proof.evidence, proof.asked);
  const hasCause = report.cause && !["none", "unknown"].includes(report.cause);
  return (
    <>
      <h2 className="verdict" data-verdict={report.verdict}>
        {report.verdict ? verdictName(report.verdict) : report.answer}
      </h2>
      {hasCause && <p className="cause">{causeName(report.cause!)}</p>}
      {report.summary && <Summary text={report.summary} />}
      {chart && (
        <div className="main-chart">
          <TimeBars chart={chart} asked={proof.asked} />
          <p className="muted">Drawn from result {chart.evidence}.</p>
        </div>
      )}
      {report.claims && (
        <>
          <h3>Claims and proof</h3>
          <ClaimList claims={report.claims} {...proof} />
        </>
      )}
      {report.next_step && <details className="next-step"><summary>Next step</summary><p>{report.next_step}</p></details>}
    </>
  );
}

function Summary({ text }: { text: string }) {
  const [isOpen, setIsOpen] = useState(false);
  const isLong = text.length > LONG_TEXT;
  return (
    <div className="summary">
      <p className={isLong && !isOpen ? "clamped" : undefined}>{text}</p>
      {isLong && (
        <button type="button" className="link" aria-expanded={isOpen} onClick={() => setIsOpen(!isOpen)}>
          {isOpen ? "Less" : "More"}
        </button>
      )}
    </div>
  );
}
