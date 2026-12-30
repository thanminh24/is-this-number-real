import { useEffect, useRef } from "react";
import { QueryText } from "../answer/query-text";
import { ResultText } from "../answer/result-text";
import { isQuery, requestText, toolName } from "../words";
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
  const { step, outcome } = action;
  const row = useRef<HTMLLIElement>(null);
  useEffect(() => {
    if (isMarked) row.current?.scrollIntoView({ block: "center" });
  }, [isMarked]);
  const tool = step.tool ?? "";
  const isHandover = tool.startsWith("ask_") || tool === "report_findings";
  return (
    <li ref={row} className={isHandover ? "handover" : undefined} aria-current={isMarked || undefined}>
      <details>
        <summary>
          <span className="muted numbers">{Math.round(step.seconds)} s</span>
          <span className="step-text">
            {tool && <b>{toolName(tool)}</b>} <span className="muted">{describeAction(action)}</span>
          </span>
          <StepTag action={action} />
        </summary>
        <div className="step-body">
          {!isQuery(tool) && <pre>{step.text ?? requestText(step.arguments)}</pre>}
          {outcome?.text && <ResultText text={outcome.text} />}
          {isQuery(tool) && <QueryText request={step.arguments} />}
        </div>
      </details>
    </li>
  );
}

function StepTag({ action: { step, outcome, triedAgain } }: { action: Action }) {
  if (step.kind === "failed") return <span className="failed">Stopped</span>;
  if (step.kind === "said") return <span className="muted">Note</span>;
  if (!outcome) return <span className="running">Running</span>;
  if (outcome.kind === "failed") return <span className="failed">{triedAgain ? "Failed, tried again" : "Failed"}</span>;
  return <span className="evidence-number">{outcome.evidence}</span>;
}
