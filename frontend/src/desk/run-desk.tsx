import { useMemo, useState, type ReactNode } from "react";
import type { Evidence, Report, Step } from "../api";
import { AnswerView } from "../answer/answer-view";
import { listActions } from "../work/actions";
import { listMembers, type RunState } from "../work/members";
import { StepList } from "../work/step-list";
import { TeamView } from "../work/team-view";
import type { Area } from "./desk";

type Props = {
  question: string;
  steps: Step[];
  isTeam: boolean;
  state: RunState;
  isMoving: boolean;
  controls: ReactNode;
  report: Report | null;
  evidence: Evidence[];
  problem?: string | null;
  footer?: ReactNode;
  onArea: (area: Area) => void;
};

export function RunDesk(props: Props) {
  const { question, steps, isTeam, state, isMoving, controls, report, evidence, problem, footer, onArea } = props;
  const [agent, setAgent] = useState<string | null>(null);
  const [marked, setMarked] = useState<string | null>(null);
  const actions = useMemo(() => listActions(steps), [steps]);
  const shown = agent ? actions.filter((action) => action.step.agent === agent) : actions;
  function mark(number: string | null) {
    setMarked(number);
    setAgent(null);
  }
  return (
    <>
      <section className="work-area" aria-label="Agents at work">
        <header className="work-head">
          <h1>{question}</h1>
          {controls}
          <TeamView members={listMembers(actions, isTeam, state)} chosen={agent} onChoose={setAgent} />
        </header>
        <div className="scroll">
          <StepList actions={shown} isTeam={isTeam} isMoving={isMoving} marked={report && marked} />
          {report && <button type="button" className="narrow-only see-answer" onClick={() => onArea("answer")}>See the answer</button>}
        </div>
      </section>
      <section className="answer-area" aria-label="Answer">
        <div className="scroll answer" aria-live="polite">
          {problem && <p role="alert" className="problem">{problem}</p>}
          {report && (
            <AnswerView
              report={report}
              evidence={evidence}
              marked={marked}
              onMark={mark}
              onShowStep={() => onArea("work")}
            />
          )}
          {!report && !problem && <p className="muted">The answer appears here when the agents finish.</p>}
        </div>
        {report && footer}
      </section>
    </>
  );
}
