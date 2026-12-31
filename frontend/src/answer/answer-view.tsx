import { useState, type ReactNode } from "react";
import type { Evidence, Report } from "../api";
import { EvidenceChart } from "../chart/evidence-chart";
import { chooseMainChart } from "../chart/find-chart";
import { Graph } from "../chart/graph";
import { timeViews } from "../chart/views";
import { causeName, countOf, verdictName } from "../words";
import { ClaimList } from "./claim-list";
import { PlainText } from "./plain-text";

type Props = {
  report: Report;
  evidence: Evidence[];
  asked: string | null;
  onShowStep: (number: string) => void;
  children?: ReactNode;
};

export function AnswerView({ report, evidence, asked, onShowStep, children }: Props) {
  const [isOpen, setIsOpen] = useState(false);
  const claims = report.claims ?? [];
  const results = new Set(claims.flatMap((claim) => claim.evidence)).size;
  return (
    <>
      <PlainText text={mainText(report)} />
      <MainChart report={report} evidence={evidence} asked={asked} />
      {report.next_step && <p className="next-step">{report.next_step}</p>}
      {report.queries?.map((query) => <pre key={query.number} className="query">{query.text}</pre>)}
      <div className="answer-foot">
        {report.verdict && <span className="verdict" data-verdict={report.verdict}>{verdictText(report)}</span>}
        {claims.length > 0 && (
          <button type="button" className="link" aria-expanded={isOpen} onClick={() => setIsOpen(!isOpen)}>
            {isOpen ? "Hide proof" : `See proof (${countOf(results, "result", "results")})`}
          </button>
        )}
        {children}
      </div>
      {isOpen && <ClaimList claims={claims} evidence={evidence} asked={asked} onShowStep={onShowStep} />}
    </>
  );
}

function mainText(report: Report): string {
  if (report.error) return "I could not finish this one. The model stopped before it had an answer. Please try again.";
  return report.text ?? report.summary ?? report.answer ?? "";
}

function verdictText(report: Report): string {
  const hasCause = report.cause && !["none", "unknown"].includes(report.cause);
  const verdict = verdictName(report.verdict!);
  return hasCause ? `${verdict}: ${causeName(report.cause!).toLowerCase()}` : verdict;
}

function MainChart({ report, evidence, asked }: Pick<Props, "report" | "evidence" | "asked">) {
  if (report.verdict) {
    const chart = chooseMainChart(report.claims ?? [], evidence, asked);
    if (!chart) return null;
    const lastDay = chart.points[chart.points.length - 1].date;
    return <div className="main-chart"><Graph views={timeViews(chart, asked ?? lastDay)} /></div>;
  }
  const charts = report.charts ?? [{ evidence: report.chart ?? "", kind: undefined }];
  return charts.map(({ evidence: number, kind }) => {
    const chosen = evidence.find((item) => item.number === number);
    return chosen && <div key={`${number} ${kind}`} className="main-chart"><EvidenceChart evidence={chosen} asked={null} kind={kind} /></div>;
  });
}
