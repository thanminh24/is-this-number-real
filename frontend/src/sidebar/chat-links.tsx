import type { RunSummary } from "../api";
import { plain } from "../words";

export function ChatLinks({ runs, page, open }: { runs: RunSummary[]; page: string; open: string }) {
  return runs.map((run) => (
    <a
      key={run.name}
      className="chat-link"
      href={`#${page}/${run.name}`}
      title={run.question}
      aria-current={run.name === open ? "page" : undefined}
    >
      {plain(run.title)}
    </a>
  ));
}
