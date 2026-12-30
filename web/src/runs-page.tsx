import { useEffect, useState } from "react";
import { describeError, load, type RunSummary, type SavedRun } from "./api";
import { ReportCard, Steps, verdictName } from "./run-view";

const STEP_MS = 700;

function Replay({ run, children }: { run: SavedRun; children?: React.ReactNode }) {
  const total = run.trace.events.length;
  const [shown, setShown] = useState(total);
  const isDone = shown >= total;
  useEffect(() => {
    if (isDone) return;
    const timer = window.setTimeout(() => setShown((count) => count + 1), STEP_MS);
    return () => window.clearTimeout(timer);
  }, [shown, isDone]);
  const tokens = run.trace.input_tokens + run.trace.output_tokens;
  return (
    <>
      <section className="card">
        <p className="question">{run.question}</p>
        <div className="ask-row spaced">
          <button type="button" onClick={() => setShown(isDone ? 0 : total)}>
            {isDone ? "Replay from the start" : "Skip to the end"}
          </button>
        </div>
        <p className="note">
          Took {Math.round(run.trace.seconds)} seconds and {tokens.toLocaleString()} tokens. Replaying is free.
        </p>
      </section>
      {isDone && <ReportCard report={run.report} evidence={run.trace.evidence} />}
      {isDone && children}
      <section className="card">
        <h2>What the agents did</h2>
        <Steps steps={run.trace.events.slice(0, shown)} />
      </section>
    </>
  );
}

function RunButton({ run, onOpen }: { run: RunSummary; onOpen: () => void }) {
  const result = run.right === null ? "" : run.right ? " · right" : " · wrong";
  return (
    <button type="button" className="card pick" onClick={onOpen}>
      <strong>{run.title.replace(/_/g, " ")}</strong>
      <span>{run.question}</span>
      <span className="note">
        {run.answer ? verdictName(run.answer).slice(0, 60) : "No answer"}{result}
      </span>
    </button>
  );
}

function useRuns(group: string) {
  const [runs, setRuns] = useState<RunSummary[] | null>(null);
  const [run, setRun] = useState<SavedRun | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  useEffect(() => {
    load<RunSummary[]>(`/api/${group}`).then(setRuns).catch((error) => setProblem(describeError(error)));
  }, [group]);
  function open(name: string) {
    load<SavedRun>(`/api/${group}/${name}`)
      .then((loaded) => {
        setRun(loaded);
        window.scrollTo(0, 0);
      })
      .catch((error) => setProblem(describeError(error)));
  }
  return { runs, run, problem, open, close: () => setRun(null) };
}

export function ExamplesPage() {
  const { runs, run, problem, open, close } = useRuns("examples");
  if (problem) return <p className="card" role="alert">{problem}</p>;
  if (run) {
    return <><button type="button" className="back" onClick={close}>All examples</button><Replay key={run.name} run={run} /></>;
  }
  if (!runs) return <p>Loading</p>;
  if (runs.length === 0) return <p className="card">No examples are saved yet.</p>;
  return <div className="picks">{runs.map((item) => <RunButton key={item.name} run={item} onOpen={() => open(item.name)} />)}</div>;
}

export function ReviewPage() {
  const { runs, run, problem, open, close } = useRuns("runs");
  const [labels, setLabels] = useState<Record<string, string>>({});
  const [set, setSet] = useState("");
  useEffect(() => {
    load<Record<string, string>>("/api/labels").then(setLabels).catch(() => setLabels({}));
  }, []);
  if (problem) return <p className="card" role="alert">{problem}</p>;
  if (run) {
    return (
      <>
        <button type="button" className="back" onClick={close}>All failed runs</button>
        <Replay key={run.name} run={run}>
          <LabelForm run={run} label={labels[run.name] ?? ""} onSaved={setLabels} />
        </Replay>
      </>
    );
  }
  if (!runs) return <p>Loading</p>;
  const wrong = runs.filter((item) => item.right === false);
  const sets = [...new Set(wrong.map((item) => item.name.split("/").slice(0, -1).join("/")))];
  const chosen = set || sets[0];
  const shown = wrong.filter((item) => item.name.startsWith(`${chosen}/`));
  const done = shown.filter((item) => labels[item.name]).length;
  if (sets.length === 0) return <p className="card">No failed runs are saved here.</p>;
  return (
    <>
      <section className="card">
        <label htmlFor="set">Which set of runs</label>
        <select id="set" value={chosen} onChange={(event) => setSet(event.target.value)}>
          {sets.map((name) => <option key={name}>{name}</option>)}
        </select>
        <p>{done} of {shown.length} failed runs have your note.</p>
      </section>
      <div className="picks">
        {shown.map((item) => (
          <RunButton
            key={item.name}
            run={{ ...item, title: `${labels[item.name] ? "Noted: " : ""}${item.title}` }}
            onOpen={() => open(item.name)}
          />
        ))}
      </div>
    </>
  );
}

function LabelForm(props: { run: SavedRun; label: string; onSaved: (labels: Record<string, string>) => void }) {
  const { run, label, onSaved } = props;
  const [text, setText] = useState(label);
  const [status, setStatus] = useState("");
  const truth = run.score?.truth ? verdictName(run.score.truth) : run.right_answer;
  function save() {
    load<Record<string, string>>("/api/labels", { name: run.name, text })
      .then((labels) => {
        onSaved(labels);
        setStatus("Saved");
      })
      .catch((error) => setStatus(describeError(error)));
  }
  return (
    <section className="card">
      <p>Right answer: <strong>{truth}</strong></p>
      <label htmlFor="label" className="spaced">What was the first thing that went wrong?</label>
      <textarea id="label" rows={2} maxLength={1000} value={text} onChange={(event) => { setText(event.target.value); setStatus(""); }} />
      <div className="ask-row"><button type="button" onClick={save} disabled={!text.trim()}>Save note</button><span role="status">{status}</span></div>
    </section>
  );
}
