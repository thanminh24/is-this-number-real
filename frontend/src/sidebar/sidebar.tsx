import { useEffect, useState } from "react";
import { load } from "../api";
import type { Route } from "../route";
import { useRunList } from "../use-runs";
import { ChatLinks } from "./chat-links";

type Working = { run_id: string; question: string } | null;

export function Sidebar({ route, version }: { route: Route; version: number }) {
  const chats = useRunList("chats", version)?.value ?? [];
  const examples = useRunList("examples")?.value ?? [];
  const [working, setWorking] = useState<Working>(null);
  useEffect(() => {
    load<Working>("/api/live").then(setWorking).catch(() => setWorking(null));
  }, [version]);
  const isNew = !["chat", "example", "review", "scores"].includes(route.page);

  return (
    <nav className="sidebar" aria-label="Chats and pages">
      <a className="new-chat" href="#new" aria-current={isNew ? "page" : undefined}>
        <span aria-hidden="true">+</span> New question
      </a>
      <div className="sidebar-lists">
        {(working || chats.length > 0) && <h2>Your questions</h2>}
        {working && (
          <a className="chat-link" href={`#chat/${working.run_id}`} aria-current={route.name === working.run_id ? "page" : undefined}>
            <span className="pulse" /> {working.question}
          </a>
        )}
        <ChatLinks runs={[...chats].reverse()} page="chat" open={route.name} />
        {examples.length > 0 && <h2>Example cases</h2>}
        <ChatLinks runs={examples} page="example" open={route.name} />
      </div>
      <div className="sidebar-foot">
        <a href="#review" aria-current={route.page === "review" ? "page" : undefined}>Review failed runs</a>
        <a href="#scores" aria-current={route.page === "scores" ? "page" : undefined}>Scores</a>
      </div>
    </nav>
  );
}
