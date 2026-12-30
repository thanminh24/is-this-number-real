import { useState } from "react";
import type { Claim, Evidence, Report, Step } from "./api";

const AGENTS: Record<string, string> = {
  analyst: "Analyst",
  lead: "Lead",
  data_analyst: "Data analyst",
  data_checker: "Data checker",
  researcher: "Researcher",
};
const ACTIONS: Record<string, string> = {
  query_data: "queried the data",
  check_loads: "checked the load records",
  search_documents: "searched the documents",
  read_document: "read a document",
  ask_data_analyst: "asked the data analyst",
  ask_data_checker: "asked the data checker",
  ask_researcher: "asked the researcher",
  report_findings: "reported back to the lead",
  submit_report: "wrote the report",
  submit_answer: "gave the answer",
};
const VERDICTS: Record<string, string> = {
  business: "Business: something real happened",
  data: "Data: the number is wrong",
  normal: "Normal variation",
  not_enough_evidence: "Not enough evidence",
};

export function verdictName(name: string): string {
  return VERDICTS[name] ?? name;
}

function plain(name: string): string {
  return name.replace(/_/g, " ");
}

function requestText(request: Step["arguments"]): string {
  const values = Object.values(request ?? {});
  return values
    .map((value) => (typeof value === "string" ? value : JSON.stringify(value, null, 2)))
    .join("\n");
}

function ResultText({ text }: { text: string }) {
  const lines = text.split("\n").filter((line) => !line.startsWith("Evidence E"));
  const width = lines[0]?.split(" | ").length ?? 0;
  const rows = lines.map((line) => line.split(" | "));
  if (width < 2 || rows.length < 2) return <pre>{lines.join("\n")}</pre>;
  return (
    <div className="table-box">
      <table>
        <thead>
          <tr>{rows[0].map((cell, index) => <th key={index}>{cell}</th>)}</tr>
        </thead>
        <tbody>
          {rows.slice(1).map((row, index) => (
            <tr key={index}>{row.map((cell, place) => <td key={place}>{cell}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function StepLine({ step, outcome }: { step: Step; outcome?: Step }) {
  const agent = AGENTS[step.agent] ?? step.agent;
  if (step.kind === "said") {
    return <li><strong>{agent}</strong> <span className="said">{step.text}</span></li>;
  }
  const action = ACTIONS[step.tool ?? ""] ?? `used ${plain(step.tool ?? "a tool")}`;
  return (
    <li>
      <details>
        <summary>
          <strong>{agent}</strong> {action}
          {outcome?.evidence && <span className="tag">{outcome.evidence}</span>}
          {outcome?.kind === "failed" && <span className="tag">had to correct it</span>}
          {!outcome && <span className="tag">working</span>}
          <span className="time">{step.seconds.toFixed(0)} s</span>
        </summary>
        <pre>{requestText(step.arguments)}</pre>
        {outcome?.text && <ResultText text={outcome.text} />}
      </details>
    </li>
  );
}

export function Steps({ steps }: { steps: Step[] }) {
  const outcomes = new Map(
    steps
      .filter((step) => step.kind === "got" || step.kind === "failed")
      .map((step) => [`${step.agent}-${step.tool}-${step.call_id}`, step]),
  );
  const shown = steps.filter((step) => step.kind === "said" || step.kind === "called");
  return (
    <ol className="steps">
      {shown.map((step, index) => (
        <StepLine
          key={index}
          step={step}
          outcome={outcomes.get(`${step.agent}-${step.tool}-${step.call_id}`)}
        />
      ))}
    </ol>
  );
}

function ClaimLine({ claim, evidence }: { claim: Claim; evidence: Evidence[] }) {
  const [open, setOpen] = useState<string | null>(null);
  const chosen = evidence.find((item) => item.number === open);
  return (
    <li>
      <p>{claim.text}</p>
      <div className="chips">
        {claim.evidence.map((number) => (
          <button
            type="button"
            className="proof"
            key={number}
            aria-expanded={open === number}
            onClick={() => setOpen(open === number ? null : number)}
          >
            {open === number ? "Hide" : "Show"} proof {number}
          </button>
        ))}
      </div>
      {chosen && (
        <div className="evidence">
          <p>{AGENTS[chosen.agent] ?? chosen.agent} {ACTIONS[chosen.tool] ?? chosen.tool}:</p>
          <pre>{requestText(chosen.request)}</pre>
          <ResultText text={chosen.result} />
        </div>
      )}
    </li>
  );
}

export function ReportCard({ report, evidence }: { report: Report; evidence: Evidence[] }) {
  if (report.error) {
    return <section className="card"><h2>No answer</h2><p>The agent stopped without a usable answer.</p></section>;
  }
  const hasCause = report.cause && !["none", "unknown"].includes(report.cause);
  return (
    <section className="card" aria-live="polite">
      <h2>{report.verdict ? verdictName(report.verdict) : report.answer}</h2>
      {hasCause && <p>Cause: <strong>{plain(report.cause!)}</strong></p>}
      {report.summary && <p>{report.summary}</p>}
      <h3 className="spaced">Proof</h3>
      <ul className="claims">
        {(report.claims ?? []).map((claim, index) => (
          <ClaimLine key={index} claim={claim} evidence={evidence} />
        ))}
      </ul>
      {report.next_step && <p><strong>Next step:</strong> {report.next_step}</p>}
    </section>
  );
}
