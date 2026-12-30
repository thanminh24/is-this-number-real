import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { AnswerView } from "../answer/answer-view";
import type { Evidence, Report, Step } from "../api";
import { findAskedDay } from "../chart/find-chart";
import { AgentCard } from "../graph/agent-card";
import { listActions } from "../work/actions";
import { listMembers, type RunState } from "../work/members";
import { StepPanel } from "../work/step-panel";

type Props = {
  question: string;
  company?: string;
  steps: Step[];
  isTeam: boolean;
  state: RunState;
  isMoving: boolean;
  seconds: number;
  controls?: ReactNode;
  report: Report | null;
  evidence: Evidence[];
  problem?: string | null;
  footer?: ReactNode;
};

export function Conversation(props: Props) {
  const { question, company, steps, isTeam, state, isMoving, seconds, controls, report, evidence, problem, footer } = props;
  const [agent, setAgent] = useState<string | null>(null);
  const [marked, setMarked] = useState<string | null>(null);
  const answer = useRef<HTMLDivElement>(null);
  const actions = useMemo(() => listActions(steps), [steps]);
  const members = listMembers(actions, isTeam, state);
  const hasAnswer = report !== null;
  useEffect(() => {
    if (hasAnswer && isTeam) answer.current?.scrollIntoView({ block: "nearest" });
  }, [hasAnswer, isTeam]);

  function showStep() {
    const owner = evidence.find((item) => item.number === marked)?.agent;
    setAgent(owner ?? null);
  }

  return (
    <div className="chat-with-panel">
      <div className="chat-scroll">
        <article className="chat">
          <div className="question">
            <p>{question}</p>
            {company && <span className="muted">{company}</span>}
          </div>
          <AgentCard
            members={members}
            steps={steps}
            state={state}
            seconds={seconds}
            controls={controls}
            chosen={agent}
            onChoose={setAgent}
          />
          <div className="answer" ref={answer} aria-live="polite">
            {problem && <p role="alert" className="problem">{problem}</p>}
            {report && <AnswerView report={report} asked={findAskedDay(question)} evidence={evidence} marked={marked} onMark={setMarked} onShowStep={showStep} />}
          </div>
          {report && footer}
        </article>
      </div>
      {agent && (
        <StepPanel
          member={members.find((member) => member.name === agent)!}
          actions={actions.filter((action) => action.step.agent === agent)}
          isMoving={isMoving}
          marked={marked}
          onClose={() => setAgent(null)}
        />
      )}
    </div>
  );
}
