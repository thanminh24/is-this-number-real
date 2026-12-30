import { agentName, shorten } from "../words";
import type { Member } from "../work/members";

type Props = { members: Member[]; chosen: string | null; onChoose: (name: string | null) => void };

const HEIGHT = 48;
const LONGEST_ACTIVITY = 90;

export function AgentGraph({ members, chosen, onChoose }: Props) {
  const [first, ...specialists] = members;
  const node = (member: Member) => (
    <AgentNode
      key={member.name}
      member={member}
      isChosen={chosen === member.name}
      onChoose={() => onChoose(chosen === member.name ? null : member.name)}
    />
  );
  return (
    <div className="graph">
      {node(first)}
      {specialists.length > 0 && (
        <>
          <Links specialists={specialists} />
          <div className="specialists">{specialists.map(node)}</div>
        </>
      )}
    </div>
  );
}

function Links({ specialists }: { specialists: Member[] }) {
  return (
    <svg className="links" viewBox={`0 0 100 ${HEIGHT}`} preserveAspectRatio="none" aria-hidden="true">
      {specialists.map((member, place) => {
        const end = ((place + 0.5) * 100) / specialists.length;
        const middle = HEIGHT / 2;
        const path = `M 50 0 C 50 ${middle}, ${end} ${middle}, ${end} ${HEIGHT}`;
        return <path key={member.name} d={path} data-state={member.state} vectorEffect="non-scaling-stroke" />;
      })}
    </svg>
  );
}

function AgentNode({ member, isChosen, onChoose }: { member: Member; isChosen: boolean; onChoose: () => void }) {
  return (
    <button
      type="button"
      className="node"
      data-state={member.state}
      aria-pressed={isChosen}
      title="Show the steps of this agent"
      onClick={onChoose}
    >
      <span className="node-name">
        <span className="state-dot" />
        <strong>{agentName(member.name)}</strong>
      </span>
      <span className="node-status">{member.status}</span>
      {member.activity && <span className="node-activity">{shorten(member.activity, LONGEST_ACTIVITY)}</span>}
      {member.counts && <span className="node-counts numbers">{member.counts}</span>}
    </button>
  );
}
