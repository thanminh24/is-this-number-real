import { agentName } from "../words";
import type { Member } from "./members";

type Props = { members: Member[]; chosen: string | null; onChoose: (name: string | null) => void };

export function TeamView({ members, chosen, onChoose }: Props) {
  return (
    <ul className="team" aria-label="Agents">
      {members.map((member) => (
        <li key={member.name} className={member.name === members[0].name ? undefined : "specialist"}>
          <button
            type="button"
            className="member"
            data-state={member.state}
            aria-pressed={chosen === member.name}
            title="Show only this agent's steps"
            disabled={members.length === 1}
            onClick={() => onChoose(chosen === member.name ? null : member.name)}
          >
            <span className="state-dot" />
            <strong>{agentName(member.name)}</strong>
            <span className="member-status">{member.status}</span>
            <span className="member-counts numbers">{member.counts}</span>
          </button>
        </li>
      ))}
    </ul>
  );
}
