import { useEffect, useRef, useState } from "react";
import { describeError, load, type LiveState, type Step } from "./api";
import { ReportCard, Steps } from "./run-view";

const EXAMPLE = "Total sales in the week of Monday 17 November 2025 look different from the week before. What happened?";
const POLL_MS = 1000;

export function AskPage() {
  const [text, setText] = useState(EXAMPLE);
  const [system, setSystem] = useState("team");
  const [runId, setRunId] = useState<string | null>(null);
  const [steps, setSteps] = useState<Step[]>([]);
  const [result, setResult] = useState<LiveState["result"]>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const seen = useRef(0);

  useEffect(() => {
    if (!runId) return;
    let stopped = false;
    let timer = 0;
    async function follow() {
      try {
        const state = await load<LiveState>(`/api/live/${runId}?after=${seen.current}`);
        if (stopped) return;
        seen.current += state.events.length;
        setSteps((earlier) => [...earlier, ...state.events]);
        if (state.result || state.error) {
          setResult(state.result);
          setProblem(state.error);
          setRunId(null);
          return;
        }
        timer = window.setTimeout(follow, POLL_MS);
      } catch (error) {
        if (stopped) return;
        setProblem(describeError(error));
        setRunId(null);
      }
    }
    follow();
    return () => {
      stopped = true;
      window.clearTimeout(timer);
    };
  }, [runId]);

  async function ask() {
    setSteps([]);
    setResult(null);
    setProblem(null);
    seen.current = 0;
    try {
      const { run_id } = await load<{ run_id: string }>("/api/live", { text, system });
      setRunId(run_id);
    } catch (error) {
      setProblem(describeError(error));
    }
  }

  return (
    <>
      <form
        className="card"
        onSubmit={(event) => {
          event.preventDefault();
          ask();
        }}
      >
        <label htmlFor="question">Your question</label>
        <textarea id="question" rows={3} maxLength={500} value={text} onChange={(event) => setText(event.target.value)} />
        <div className="ask-row">
          <select aria-label="Who works on it" value={system} onChange={(event) => setSystem(event.target.value)}>
            <option value="team">The team</option>
            <option value="single">One agent</option>
          </select>
          <button type="submit" disabled={runId !== null || text.trim().length < 5}>
            {runId ? "Working" : "Ask"}
          </button>
        </div>
        <p className="note">This calls the model and usually takes one to three minutes. Saved examples need no key.</p>
      </form>
      {problem && <p className="card" role="alert">{problem}</p>}
      {result && <ReportCard report={result.report} evidence={result.trace.evidence} />}
      {steps.length > 0 && <section className="card"><h2>What the agents did</h2><Steps steps={steps} /></section>}
    </>
  );
}
