import { useState, type FormEvent } from "react";
import { deleteChat, describeError, renameChat, type RunSummary } from "../api";
import { plain } from "../words";

type Panel = "none" | "menu" | "rename" | "delete";
type Props = { run: RunSummary; isOpen: boolean; onChange: () => void };

const LONGEST_TITLE = 100;

/** One saved chat, with a small menu to rename or delete it. */
export function ChatRow({ run, isOpen, onChange }: Props) {
  const [panel, setPanel] = useState<Panel>("none");
  const [title, setTitle] = useState("");
  const [problem, setProblem] = useState<string | null>(null);
  const shown = plain(run.title);

  function show(next: Panel) {
    setProblem(null);
    setTitle(shown.slice(0, LONGEST_TITLE));
    setPanel(next);
  }

  function finish(change: Promise<unknown>, after: () => void = () => undefined) {
    change
      .then(() => {
        setPanel("none");
        after();
        onChange();
      })
      .catch((error) => setProblem(describeError(error)));
  }

  function rename(event: FormEvent) {
    event.preventDefault();
    finish(renameChat(run.thread, title.trim()));
  }

  function leave() {
    if (isOpen) window.location.hash = "new";
  }

  return (
    <div className="chat-row" onKeyDown={(event) => event.key === "Escape" && show("none")}>
      <a className="chat-link" href={`#chat/${run.name}`} title={run.question} aria-current={isOpen ? "page" : undefined}>
        {shown}
      </a>
      <button
        type="button"
        className="options"
        aria-label={`Options for ${shown}`}
        aria-expanded={panel !== "none"}
        onClick={() => show(panel === "none" ? "menu" : "none")}
      >
        ...
      </button>
      {panel === "menu" && (
        <div className="chat-changes">
          <button type="button" onClick={() => show("rename")}>Rename</button>
          <button type="button" onClick={() => show("delete")}>Delete</button>
        </div>
      )}
      {panel === "rename" && (
        <form className="chat-changes" onSubmit={rename}>
          <input autoFocus aria-label="New name" maxLength={LONGEST_TITLE} value={title} onChange={(event) => setTitle(event.target.value)} />
          <button type="submit" className="primary" disabled={!title.trim()}>Save</button>
          <button type="button" onClick={() => show("none")}>Cancel</button>
        </form>
      )}
      {panel === "delete" && (
        <div className="chat-changes">
          <p>Delete this chat for good?</p>
          <button type="button" onClick={() => finish(deleteChat(run.thread), leave)}>Delete chat</button>
          <button type="button" autoFocus onClick={() => show("none")}>Keep it</button>
        </div>
      )}
      {problem && <p role="alert" className="problem chat-changes">{problem}</p>}
    </div>
  );
}
