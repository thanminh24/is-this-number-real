import { useState, type ReactNode } from "react";
import { duration } from "../words";
import type { Member, RunState } from "../work/members";
import { AgentGraph } from "./agent-graph";

type Props = {
  members: Member[];
  state: RunState;
  seconds: number;
  controls?: ReactNode;
  chosen: string | null;
  onChoose: (name: string | null) => void;
};

/** Open while the agents work, then one quiet line under the answer. */
export function AgentCard({ members, state, seconds, controls, chosen, onChoose }: Props) {
  const isWorking = state === "working";
  const [isOpen, setIsOpen] = useState(isWorking);
  return (
    <section className="agent-card" data-open={isOpen || undefined} aria-label="Agents at work">
      <button type="button" className="card-head" aria-expanded={isOpen} onClick={() => setIsOpen(!isOpen)}>
        {isWorking && <span className="pulse" />}
        {isWorking ? "Working" : isOpen ? "Hide how it was found" : "See how it was found"}
        <span className="muted numbers">{duration(seconds)}</span>
      </button>
      {isOpen && (
        <div className="card-body">
          {members.length > 0 && <AgentGraph members={members} chosen={chosen} onChoose={onChoose} />}
          {controls}
        </div>
      )}
    </section>
  );
}
