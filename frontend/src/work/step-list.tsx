import { useEffect, useRef } from "react";
import { PlainText } from "../answer/plain-text";
import { ResultText } from "../answer/result-text";
import { describeMeasurement, isMeasurement, isQuery, requestText, toolName } from "../words";
import { describeAction, type Action } from "./actions";

type Props = { actions: Action[]; isMoving: boolean; marked: string | null };

export function StepList({ actions, isMoving, marked }: Props) {
  const list = useRef<HTMLOListElement>(null);
  useEffect(() => {
    if (isMoving) list.current?.lastElementChild?.scrollIntoView({ block: "nearest" });
  }, [actions.length, isMoving]);
  return (
    <ol className="steps" ref={list}>
      {actions.map((action, index) => (
        <StepRow
          key={index}
          action={action}
          isMarked={marked !== null && action.outcome?.evidence === marked}
        />
      ))}
    </ol>
  );
}

function StepRow({ action, isMarked }: { action: Action; isMarked: boolean }) {
  const { step } = action;
  const row = useRef<HTMLLIElement>(null);
  useEffect(() => {
    if (isMarked) row.current?.scrollIntoView({ block: "center" });
  }, [isMarked]);
  const tool = step.tool ?? "";
  const isHandover = tool.startsWith("ask_") || tool === "report_findings";
  return (
    <li ref={row} className={isHandover ? "handover" : undefined} aria-current={isMarked || undefined}>
      <details open={isMarked || undefined}>
        <summary>
          <span className="muted numbers">{Math.round(step.seconds)} s</span>
          <span className="step-text">
            {tool && <b>{toolName(tool)}</b>} <span className="muted">{describeAction(action)}</span>
          </span>
          <StepTag action={action} />
        </summary>
        <div className="step-body"><StepBody action={action} /></div>
      </details>
    </li>
  );
}

function StepBody({ action: { step, outcome } }: { action: Action }) {
  if (isQuery(step.tool) && outcome?.kind === "failed") return <p className="muted">The database could not run this one.</p>;
  if (isQuery(step.tool)) return outcome?.text ? <ResultText text={outcome.text} /> : null;
  const told = step.arguments?.claims ?? step.arguments?.findings;
  if (Array.isArray(told)) return <PlainText text={listFacts(step.arguments!, told)} />;
  const asked = isMeasurement(step.tool) && step.arguments ? describeMeasurement(step.arguments) : requestText(step.arguments);
  return (
    <>
      <PlainText text={step.text ?? asked} />
      {outcome?.text && (step.tool?.startsWith("ask_") ? <PlainText text={outcome.text} /> : <ResultText text={outcome.text} />)}
    </>
  );
}

function listFacts(given: Record<string, unknown>, facts: { text?: string }[]): string {
  const first = given.text ?? given.summary ?? given.answer;
  const missing = given.not_found ? `Not found: ${given.not_found}` : "";
  return [first ?? "", ...facts.map((fact) => `- ${fact.text ?? ""}`), missing].join("\n");
}

function StepTag({ action: { step, outcome, triedAgain } }: { action: Action }) {
  if (step.kind === "failed") return <span className="failed">Stopped</span>;
  if (step.kind === "said") return <span className="muted">Note</span>;
  if (!outcome) return <span className="running">Running</span>;
  if (outcome.kind === "failed") return <span className="failed">{triedAgain ? "Failed, tried again" : "Failed"}</span>;
  return <span className="muted">Done</span>;
}
