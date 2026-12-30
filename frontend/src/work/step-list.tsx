import { useEffect, useRef } from "react";
import { ResultText } from "../answer/result-text";
import { agentName, countOf, requestText, toolName } from "../words";
import type { Action } from "./actions";

type Props = { actions: Action[]; isTeam: boolean; isMoving: boolean; marked: string | null };

export function StepList({ actions, isTeam, isMoving, marked }: Props) {
  const list = useRef<HTMLOListElement>(null);
  useEffect(() => {
    if (isMoving) list.current?.lastElementChild?.scrollIntoView({ block: "nearest" });
  }, [actions.length, isMoving]);
  return (
    <ol className={isTeam ? "steps team-steps" : "steps"} ref={list}>
      {actions.map((action, index) => (
        <StepRow
          key={index}
          action={action}
          isTeam={isTeam}
          isMarked={marked !== null && action.outcome?.evidence === marked}
        />
      ))}
    </ol>
  );
}

function StepRow({ action, isTeam, isMarked }: { action: Action; isTeam: boolean; isMarked: boolean }) {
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
          {isTeam && <span className="step-agent">{agentName(step.agent)}</span>}
          <span className="step-text">
            {tool && <b>{toolName(tool)}</b>} <span className="muted">{shortDetail(action)}</span>
          </span>
          <StepTag action={action} />
        </summary>
        <div className="step-body">
          <pre>{step.text ?? requestText(step.arguments)}</pre>
          {outcome?.text && <ResultText text={outcome.text} />}
        </div>
      </details>
    </li>
  );
}

function shortDetail({ step }: Action): string {
  const findings = step.arguments?.findings;
  if (Array.isArray(findings)) return countOf(findings.length, "finding", "findings");
  if (step.tool?.startsWith("submit_")) return "";
  return step.text ?? requestText(step.arguments);
}

function StepTag({ action: { step, outcome, triedAgain } }: { action: Action }) {
  if (step.kind === "failed") return <span className="failed">Stopped</span>;
  if (step.kind === "said") return <span className="muted">Note</span>;
  if (!outcome) return <span className="running">Running</span>;
  if (outcome.kind === "failed") return <span className="failed">{triedAgain ? "Failed, tried again" : "Failed"}</span>;
  return <span className="evidence-number">{outcome.evidence}</span>;
}
