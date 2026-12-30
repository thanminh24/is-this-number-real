import { useEffect, useState, type FormEvent } from "react";
import { describeError, load, type SavedRun } from "../api";
import { verdictName } from "../words";

export type Notes = Record<string, string>;

type Props = { run: SavedRun; note: string; onSaved: (notes: Notes) => void };

export function NoteForm({ run, note, onSaved }: Props) {
  const [text, setText] = useState(note);
  const [status, setStatus] = useState("");
  useEffect(() => setText(note), [note]);
  const rightAnswer = run.score?.truth ? verdictName(run.score.truth) : run.right_answer;

  function save(event: FormEvent) {
    event.preventDefault();
    load<Notes>("/api/labels", { name: run.name, text })
      .then((notes) => {
        onSaved(notes);
        setStatus("Saved");
      })
      .catch((error) => setStatus(describeError(error)));
  }

  return (
    <form className="note-form" onSubmit={save}>
      <p>Right answer: <strong>{rightAnswer}</strong></p>
      <label htmlFor="note">What was the first thing that went wrong?</label>
      <textarea
        id="note"
        rows={3}
        maxLength={1000}
        value={text}
        onChange={(event) => {
          setText(event.target.value);
          setStatus("");
        }}
      />
      <div>
        <button type="submit" className="primary" disabled={!text.trim()}>Save note</button>
        <span role="status" className="muted">{status}</span>
      </div>
    </form>
  );
}
