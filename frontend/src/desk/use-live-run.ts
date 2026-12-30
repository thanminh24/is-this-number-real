import { useEffect, useState } from "react";
import { describeError, load, type LiveState, type Step } from "../api";

const POLL_MS = 1000;
const TRIES = 5;

export type Question = { text: string; system: "team" | "single" };
type Progress = {
  question: Question;
  runId: string | null;
  steps: Step[];
  result: LiveState["result"];
  problem: string | null;
};

export type LiveRun = {
  progress: Progress | null;
  isWorking: boolean;
  ask: (question: Question) => Promise<void>;
  clear: () => void;
};

export function useLiveRun(): LiveRun {
  const [progress, setProgress] = useState<Progress | null>(null);
  const runId = progress?.runId ?? null;
  const update = (change: (earlier: Progress) => Partial<Progress>) =>
    setProgress((earlier) => earlier && { ...earlier, ...change(earlier) });

  useEffect(() => {
    if (!runId) return;
    let isStopped = false;
    let timer = 0;
    let seen = 0;
    let failures = 0;
    async function follow() {
      try {
        const state = await load<LiveState>(`/api/live/${runId}?after=${seen}`);
        if (isStopped) return;
        failures = 0;
        seen += state.events.length;
        const isOver = state.result !== null || state.error !== null;
        update((earlier) => ({
          steps: [...earlier.steps, ...state.events],
          result: state.result,
          problem: state.error,
          runId: isOver ? null : runId,
        }));
        if (isOver) return;
      } catch (error) {
        if (isStopped) return;
        failures += 1;
        if (failures === TRIES) {
          update(() => ({ problem: describeError(error), runId: null }));
          return;
        }
      }
      timer = window.setTimeout(follow, POLL_MS);
    }
    follow();
    return () => {
      isStopped = true;
      window.clearTimeout(timer);
    };
  }, [runId]);

  async function ask(question: Question) {
    const { run_id } = await load<{ run_id: string }>("/api/live", question);
    setProgress({ question, runId: run_id, steps: [], result: null, problem: null });
  }
  return { progress, isWorking: runId !== null, ask, clear: () => setProgress(null) };
}
