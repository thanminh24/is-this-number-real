import type { Route } from "../route";
import { useCurrentRun, useRunList } from "../use-runs";
import { ChatLinks } from "./chat-links";

export function Sidebar({ route, version, showsTests }: { route: Route; version: number; showsTests: boolean }) {
  const saved = useRunList("chats", version)?.value ?? [];
  const chats = saved.filter((run) => run.thread === run.name);
  const examples = useRunList("examples")?.value ?? [];
  const current = useCurrentRun(version);
  const working = current?.run_id === current?.thread ? current : null;
  const isNew = !["chat", "example", "review", "claims", "scores"].includes(route.page);

  return (
    <nav className="sidebar" aria-label="Chats and pages">
      <a className="new-chat" href="#new" aria-current={isNew ? "page" : undefined}>
        <span aria-hidden="true">+</span> New chat
      </a>
      <div className="sidebar-lists">
        {(working || chats.length > 0) && <h2>Your chats</h2>}
        {working && (
          <a className="chat-link" href={`#chat/${working.thread}`} aria-current={route.name === working.thread ? "page" : undefined}>
            <span className="pulse" /> {working.question}
          </a>
        )}
        <ChatLinks runs={[...chats].reverse()} page="chat" open={route.name} />
        {examples.length > 0 && <h2>Example cases</h2>}
        <ChatLinks runs={examples} page="example" open={route.name} />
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
