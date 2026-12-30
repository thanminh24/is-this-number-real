import { useState, type FormEvent } from "react";
import { describeError } from "../api";
import type { Question } from "./use-live-run";

const SHORTEST_QUESTION = 5;
const LONGEST_QUESTION = 500;
const EXAMPLE = "Total sales in the week of Monday 17 November 2025 look different from the week before. What happened?";
const CHOICES: { system: Question["system"]; name: string }[] = [
  { system: "team", name: "Team of four" },
  { system: "single", name: "One agent" },
];

export function QuestionForm({ onAsk }: { onAsk: (question: Question) => Promise<void> }) {
  const [text, setText] = useState("");
  const [system, setSystem] = useState<Question["system"]>("team");
  const [isSending, setIsSending] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setProblem(null);
    setIsSending(true);
    try {
      await onAsk({ text: text.trim(), system });
    } catch (error) {
      setProblem(describeError(error));
      setIsSending(false);
    }
  }

  return (
    <form className="question-form" onSubmit={submit}>
      <label htmlFor="question">Which number changed, where and when?</label>
      <textarea id="question" rows={4} maxLength={LONGEST_QUESTION} value={text} onChange={(event) => setText(event.target.value)} />
      <button type="button" className="link" onClick={() => setText(EXAMPLE)}>Use an example</button>
      <fieldset>
        <legend>Who works on it</legend>
        {CHOICES.map((choice) => (
          <label key={choice.system}>
            <input type="radio" name="system" checked={system === choice.system} onChange={() => setSystem(choice.system)} />
            {choice.name}
          </label>
        ))}
      </fieldset>
      {problem && <p role="alert" className="problem">{problem}</p>}
      <button type="submit" className="primary" disabled={isSending || text.trim().length < SHORTEST_QUESTION}>
        {isSending ? "Starting" : "Ask"}
      </button>
    </form>
  );
}
