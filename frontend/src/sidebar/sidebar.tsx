import type { Route } from "../route";
import { useCurrentRun, useRunList } from "../use-runs";
import { ChatRow } from "./chat-row";

type Props = { route: Route; version: number; showsTests: boolean; onChange: () => void };

export function Sidebar({ route, version, showsTests, onChange }: Props) {
  const saved = useRunList("chats", version)?.value ?? [];
  const chats = saved.filter((run) => run.thread === run.name);
  const current = useCurrentRun(version);
  const working = current?.run_id === current?.thread ? current : null;
  const isNew = !["chat", "example", "review", "claims", "scores", "overview"].includes(route.page);

  return (
    <nav className="sidebar" aria-label="Chats and pages">
      <a className="new-chat" href="#new" aria-current={isNew ? "page" : undefined}>
        <span aria-hidden="true">+</span> New chat
      </a>
      <a href="#overview" aria-current={route.page === "overview" ? "page" : undefined}>Data overview</a>
      <div className="sidebar-lists">
        {(working || chats.length > 0) && <h2>Your chats</h2>}
        {working && (
          <a className="chat-link" href={`#chat/${working.thread}`} aria-current={route.name === working.thread ? "page" : undefined}>
            <span className="pulse" /> {working.question}
          </a>
        )}
        {[...chats].reverse().map((run) => (
          <ChatRow key={run.name} run={run} isOpen={route.name === run.name} onChange={onChange} />
        ))}
      </div>
      {showsTests && (
        <div className="sidebar-foot">
          <a href="#review" aria-current={route.page === "review" ? "page" : undefined}>Review failed runs</a>
          <a href="#claims" aria-current={route.page === "claims" ? "page" : undefined}>Mark claims</a>
          <a href="#scores" aria-current={route.page === "scores" ? "page" : undefined}>Scores</a>
        </div>
      )}
    </nav>
  );
}
