import type { RunSummary } from "../api";
import { plain } from "../words";

type Props = { run: RunSummary; page: string; note: string; isOpen: boolean; onOpen: () => void };

export function CaseRow({ run, page, note, isOpen, onOpen }: Props) {
  return (
    <a className="case" href={`#${page}/${run.name}`} aria-current={isOpen || undefined} onClick={onOpen} title={run.question}>
      <strong>{plain(run.title)}</strong>
      <span className="case-question">{run.question}</span>
      <span className="muted numbers">{note}</span>
    </a>
  );
}
