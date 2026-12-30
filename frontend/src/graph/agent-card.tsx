import { useEffect, useState, type ReactNode } from "react";
import type { Step } from "../api";
import { countOf, duration } from "../words";
import type { Member, RunState } from "../work/members";
import { AgentGraph } from "./agent-graph";

type Props = {
  members: Member[];
  steps: Step[];
  state: RunState;
  seconds: number;
  controls?: ReactNode;
  chosen: string | null;
  onChoose: (name: string | null) => void;
};

const STATE_WORDS = { working: "Working", done: "Finished", stopped: "Stopped" };

export function AgentCard({ members, steps, state, seconds, controls, chosen, onChoose }: Props) {
  const [isOpen, setIsOpen] = useState(state === "working");
  useEffect(() => setIsOpen(state === "working"), [state]);
  const proofs = steps.filter((step) => step.kind === "got" && step.evidence).length;
  const summary = [
    countOf(members.filter((member) => member.state !== "idle").length, "agent", "agents"),
    countOf(proofs, "result", "results"),
    duration(seconds),
  ].join(" · ");
  return (
    <section className="agent-card" data-state={state} aria-label="Agents at work">
      <button type="button" className="card-head" aria-expanded={isOpen} onClick={() => setIsOpen(!isOpen)}>
        <span className={state === "working" ? "pulse" : "state-dot"} />
        <strong>{STATE_WORDS[state]}</strong>
        <span className="muted numbers">{summary}</span>
        <span className="card-toggle">{isOpen ? "Hide" : "Show agents"}</span>
      </button>
      {isOpen && (
        <div className="card-body">
          <AgentGraph members={members} chosen={chosen} onChoose={onChoose} />
          {controls}
        </div>
      )}
    </section>
  );
}
