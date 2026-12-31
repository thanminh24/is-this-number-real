import { useMemo, useRef, useState, type ReactNode } from "react";
import { AnswerView } from "../answer/answer-view";
import type { Evidence, Report, Step } from "../api";
import { findAskedDay } from "../chart/find-chart";
import { AgentCard } from "../graph/agent-card";
import { listActions } from "../work/actions";
import { listMembers, type RunState } from "../work/members";
import { StepPanel } from "../work/step-panel";
import { useStartInView } from "./use-start-in-view";

type Props = {
  question: string;
  company?: string;
  steps: Step[];
  state: RunState;
  isMoving: boolean;
  seconds: number;
  controls?: ReactNode;
  report: Report | null;
  evidence: Evidence[];
  footer?: ReactNode;
  isLatest?: boolean;
};

/** One question and its answer. */
export function Turn(props: Props) {
  const { question, company, steps, state, isMoving, seconds, controls, report, evidence, footer, isLatest } = props;
  const [agent, setAgent] = useState<string | null>(null);
  const [marked, setMarked] = useState<string | null>(null);
  const box = useRef<HTMLElement>(null);
  const actions = useMemo(() => listActions(steps), [steps]);
  const members = listMembers(actions, state);
  const isWorking = state === "working";
  useStartInView(box, isWorking || Boolean(isLatest));

  function showStep(number: string) {
    setMarked(number);
    setAgent(evidence.find((item) => item.number === number)?.agent ?? null);
  }

  const chosen = members.find((member) => member.name === agent);
  const canReplay = isWorking && Boolean(controls);

  const card = (members.length > 0 || canReplay) && (
    <AgentCard members={members} state={state} seconds={seconds} controls={controls} chosen={agent} onChoose={setAgent} />
  );
  return (
    <article className="turn" ref={box}>
      <div className="question">
        <p>{question}</p>
        {company && <span className="muted">{company}</span>}
      </div>
      {isWorking && (card || <p className="thinking"><span className="pulse" /> Reading your question</p>)}
      <div className="answer" aria-live="polite">
        {report && <AnswerView report={report} asked={findAskedDay(question)} evidence={evidence} onShowStep={showStep}>{!isWorking && card}</AnswerView>}
      </div>
      {report && footer}
      {chosen && (
        <StepPanel
          member={chosen}
          actions={actions.filter((action) => action.step.agent === chosen.name)}
          isMoving={isMoving}
          marked={marked}
          onClose={() => setAgent(null)}
        />
      )}
    </article>
  );
}
