import { useEffect, useState } from "react";
import { describeError, load, type RunSummary } from "../api";
import { verdictName } from "../words";
import { CaseRow } from "./case-row";
import { Desk, EmptyDesk, type Area } from "./desk";
import { NoteForm, type Notes } from "./note-form";
import { SavedRunDesk } from "./saved-run-desk";
import { useRunList, useSavedRun } from "./use-runs";

const setOf = (name: string) => name.split("/").slice(0, -1).join("/");
const tryOf = (name: string) => name.split("-").pop();

function describeRun(run: RunSummary, notes: Notes): string {
  const answer = run.answer ? `Said: ${verdictName(run.answer)}` : "No answer";
  return `Try ${tryOf(run.name)}${notes[run.name] ? ", has a note" : ""}. ${answer}`;
}

export function ReviewPage({ name }: { name: string }) {
  const [area, setArea] = useState<Area>(name ? "work" : "list");
  const [notes, setNotes] = useState<Notes>({});
  const [notesProblem, setNotesProblem] = useState<string | null>(null);
  const [set, setSet] = useState(setOf(name));
  const list = useRunList("runs");
  const saved = useSavedRun("runs", name);
  useEffect(() => {
    load<Notes>("/api/labels").then(setNotes).catch((error) => setNotesProblem(describeError(error)));
  }, []);

  const failed = (list?.value ?? []).filter((run) => run.right === false);
  const sets = [...new Set(failed.map((run) => setOf(run.name)))];
  const chosenSet = set || sets[0];
  const shown = failed.filter((run) => setOf(run.name) === chosenSet);
  const noted = shown.filter((run) => notes[run.name]).length;
  const problem = list?.problem ?? saved?.problem ?? notesProblem;

  function openArea() {
    if (saved?.value) {
      const footer = <NoteForm run={saved.value} note={notes[name] ?? ""} onSaved={setNotes} />;
      return <SavedRunDesk key={name} run={saved.value} playsAtOnce={false} footer={footer} onArea={setArea} />;
    }
    if (problem) return <EmptyDesk><p role="alert" className="problem">{problem}</p></EmptyDesk>;
    return <EmptyDesk><p className="muted">{name ? "Loading" : "Choose a failed run."}</p></EmptyDesk>;
  }

  return (
    <Desk
      area={area}
      onArea={setArea}
      list={
        <>
          <h2>Failed runs</h2>
          {list?.value && sets.length === 0 && <p className="muted list-note">No failed runs are saved.</p>}
          {sets.length > 0 && (
            <div className="list-note">
              <label htmlFor="set">Set</label>
              <select id="set" value={chosenSet} onChange={(event) => setSet(event.target.value)}>
                {sets.map((item) => <option key={item}>{item}</option>)}
              </select>
              <p className="muted">{noted} of {shown.length} have a note</p>
            </div>
          )}
          <div className="scroll">
            {shown.map((run) => (
              <CaseRow
                key={run.name}
                run={run}
                page="review"
                note={describeRun(run, notes)}
                isOpen={run.name === name}
                onOpen={() => setArea("work")}
              />
            ))}
          </div>
        </>
      }
    >
      {openArea()}
    </Desk>
  );
}
