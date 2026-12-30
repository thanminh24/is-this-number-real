import { useState, type FormEvent, type KeyboardEvent } from "react";
import { describeError, load, type FoundTable, type System, type Upload } from "../api";
import { AttachButton } from "./attach-button";
import { DataChoice } from "./data-choice";

const SHORTEST_QUESTION = 5;
const LONGEST_QUESTION = 500;

type Props = {
  text: string;
  onText: (text: string) => void;
  uploads: Upload[];
  uploadId: string;
  onChoose: (uploadId: string) => void;
  onTable: (found: FoundTable) => void;
  onUpload: (upload: Upload) => void;
  onUploads: (uploads: Upload[]) => void;
  onStart: () => void;
};

export function Composer(props: Props) {
  const { text, onText, uploads, uploadId, onChoose, onTable, onUpload, onUploads, onStart } = props;
  const [system, setSystem] = useState<System>("team");
  const [isSending, setIsSending] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const canSend = !isSending && text.trim().length >= SHORTEST_QUESTION;

  async function send(event?: FormEvent) {
    event?.preventDefault();
    if (!canSend) return;
    setProblem(null);
    setIsSending(true);
    try {
      const question = { text: text.trim(), system, upload_id: uploadId || null };
      const { run_id } = await load<{ run_id: string }>("/api/live", question);
      onStart();
      window.location.hash = `chat/${run_id}`;
    } catch (error) {
      setProblem(describeError(error));
      setIsSending(false);
    }
  }

  function sendOnEnter(event: KeyboardEvent) {
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
    event.preventDefault();
    send();
  }

  return (
    <form className="composer" onSubmit={send}>
      <textarea
        rows={2}
        maxLength={LONGEST_QUESTION}
        aria-label="Your question"
        placeholder="Ask why a number changed. Name the number, the place and the week."
        value={text}
        onChange={(event) => onText(event.target.value)}
        onKeyDown={sendOnEnter}
      />
      <div className="composer-row">
        <AttachButton uploadId={uploadId} onTable={onTable} onUpload={onUpload} onProblem={setProblem} />
        <DataChoice uploads={uploads} uploadId={uploadId} onChoose={onChoose} onUploads={onUploads} onProblem={setProblem} />
        <select aria-label="Who works on it" value={system} onChange={(event) => setSystem(event.target.value as System)}>
          <option value="team">Team of agents</option>
          <option value="single">One agent</option>
        </select>
        <button type="submit" className="send" aria-label="Send" disabled={!canSend}>
          <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 13V3M3.5 7.5 8 3l4.5 4.5" /></svg>
        </button>
      </div>
      {problem && <p role="alert" className="problem">{problem}</p>}
    </form>
  );
}
