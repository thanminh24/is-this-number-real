import { useEffect } from "react";
import { agentName } from "../words";
import type { Action } from "./actions";
import type { Member } from "./members";
import { StepList } from "./step-list";

type Props = { member: Member; actions: Action[]; isMoving: boolean; marked: string | null; onClose: () => void };

export function StepPanel({ member, actions, isMoving, marked, onClose }: Props) {
  useEffect(() => {
    const close = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [onClose]);
  return (
    <aside className="step-panel" aria-label={`Steps of the ${agentName(member.name).toLowerCase()}`}>
      <header>
        <div>
          <h2>{agentName(member.name)}</h2>
          <p className="muted">{[member.status, member.counts].filter(Boolean).join(". ")}</p>
        </div>
        <button type="button" onClick={onClose}>Close</button>
      </header>
      <div className="panel-scroll">
        {actions.length === 0 && <p className="muted blank">No steps yet.</p>}
        <StepList key={member.name} actions={actions} isMoving={isMoving} marked={marked} />
      </div>
    </aside>
  );
}
