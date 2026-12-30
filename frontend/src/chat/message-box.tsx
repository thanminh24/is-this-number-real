import { useState, type FormEvent, type KeyboardEvent, type ReactNode } from "react";
import { describeError } from "../api";

const SHORTEST = 2;
const LONGEST = 500;

type Props = {
  text: string;
  onText: (text: string) => void;
  placeholder: string;
  isBlocked?: boolean;
  onSend: () => Promise<void>;
  children?: (showProblem: (problem: string | null) => void) => ReactNode;
};

/** The box people type in. Extra controls go in the row under the text. */
export function MessageBox({ text, onText, placeholder, isBlocked = false, onSend, children }: Props) {
  const [isSending, setIsSending] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const canSend = !isBlocked && !isSending && text.trim().length >= SHORTEST;

  async function send(event?: FormEvent) {
    event?.preventDefault();
    if (!canSend) return;
    setProblem(null);
    setIsSending(true);
    await onSend().catch((error) => setProblem(describeError(error)));
    setIsSending(false);
  }

  function sendOnEnter(event: KeyboardEvent) {
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
    event.preventDefault();
    send();
  }

  return (
    <form className={children ? "composer" : "composer one-row"} onSubmit={send}>
      <textarea
        rows={children ? 2 : 1}
        maxLength={LONGEST}
        aria-label="Your question"
        placeholder={placeholder}
        value={text}
        onChange={(event) => onText(event.target.value)}
        onKeyDown={sendOnEnter}
      />
      <div className="composer-row">
        {children?.(setProblem)}
        <button type="submit" className="send" aria-label="Send" disabled={!canSend}>
          <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 13V3M3.5 7.5 8 3l4.5 4.5" /></svg>
        </button>
      </div>
      {problem && <p role="alert" className="problem">{problem}</p>}
    </form>
  );
}
