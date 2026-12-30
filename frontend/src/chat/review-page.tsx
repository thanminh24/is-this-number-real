import { useEffect, useState } from "react";
import { describeError, load, type RunSummary } from "../api";
import { useRunList } from "../use-runs";
import { countOf, plain, verdictName } from "../words";
import { NoteForm, type Notes } from "./note-form";
import { SavedChat } from "./saved-chat";

const setOf = (name: string) => name.split("/").slice(0, -1).join("/");
const tryOf = (name: string) => name.split("-").pop();

export function ReviewPage({ name }: { name: string }) {
  const [notes, setNotes] = useState<Notes>({});
  const [problem, setProblem] = useState<string | null>(null);
  const list = useRunList("runs");
  useEffect(() => {
    load<Notes>("/api/labels").then(setNotes).catch((error) => setProblem(describeError(error)));
  }, []);
  const failed = (list?.value ?? []).filter((run) => run.right === false);

  if (name) {
    const place = failed.findIndex((run) => run.name === name);
    return (
      <>
        <ReviewSteps back={failed[place - 1]} next={failed[place + 1]} />
        <SavedChat
          key={name}
          group="runs"
          name={name}
          footer={(run) => <NoteForm run={run} note={notes[name] ?? ""} onSaved={setNotes} />}
        />
      </>
    );
  }
  const sets = [...new Set(failed.map((run) => setOf(run.name)))];
  return (
    <div className="plain-page">
      <h1>Failed runs</h1>
      <p className="muted">Open a run and write the first thing that went wrong.</p>
      {(problem ?? list?.problem) && <p role="alert" className="problem">{problem ?? list?.problem}</p>}
      {list?.value && failed.length === 0 && <p>No failed runs are saved.</p>}
      {sets.map((set) => <FailedSet key={set} set={set} runs={failed.filter((run) => setOf(run.name) === set)} notes={notes} />)}
    </div>
  );
}

function FailedSet({ set, runs, notes }: { set: string; runs: RunSummary[]; notes: Notes }) {
  const noted = runs.filter((run) => notes[run.name]).length;
  return (
    <section>
      <h2>{set} <span className="muted">{noted} of {countOf(runs.length, "run", "runs")} noted</span></h2>
      <ul className="failed-runs">
        {runs.map((run) => (
          <li key={run.name}>
            <a href={`#review/${run.name}`} title={run.question}>
              <strong>{plain(run.title)}</strong>
              <span className="muted">{run.answer ? `Said: ${verdictName(run.answer)}` : "No answer"}</span>
              <span className="muted">{notes[run.name] ? "Noted" : `Try ${tryOf(run.name)}`}</span>
            </a>
          </li>
        ))}
      </ul>
    </section>
  );
}

function ReviewSteps({ back, next }: { back?: RunSummary; next?: RunSummary }) {
  return (
    <nav className="review-steps" aria-label="Failed runs">
      <a href="#review">All failed runs</a>
      {back && <a href={`#review/${back.name}`}>Previous</a>}
      {next && <a href={`#review/${next.name}`}>Next</a>}
    </nav>
  );
}
