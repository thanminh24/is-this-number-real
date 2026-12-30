import { useEffect, useState } from "react";
import { describeError, load, MissingError, type LiveState, type Step } from "../api";

const POLL_MS = 1000;
const TRIES = 5;

type LiveRun = { state: LiveState | null; steps: Step[]; isMissing: boolean; problem: string | null };
const NOTHING: LiveRun = { state: null, steps: [], isMissing: false, problem: null };

export function useLiveRun(runId: string, onEnd: () => void): LiveRun {
  const [run, setRun] = useState<LiveRun>(NOTHING);
  useEffect(() => {
    let isStopped = false;
    let timer = 0;
    let steps: Step[] = [];
    let failures = 0;
    async function follow() {
      try {
        const state = await load<LiveState>(`/api/live/${runId}?after=${steps.length}`);
        if (isStopped) return;
        failures = 0;
        steps = [...steps, ...state.events];
        setRun({ ...NOTHING, state, steps });
        if (state.result || state.error) return onEnd();
      } catch (error) {
        if (isStopped) return;
        if (error instanceof MissingError) return setRun({ ...NOTHING, isMissing: true });
        failures += 1;
        if (failures === TRIES) return setRun((earlier) => ({ ...earlier, problem: describeError(error) }));
      }
      timer = window.setTimeout(follow, POLL_MS);
    }
    follow();
    return () => {
      isStopped = true;
      window.clearTimeout(timer);
    };
  }, [runId, onEnd]);
  return run;
}
