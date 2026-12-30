import { SavedTurn } from "./saved-chat";
import { Turn } from "./turn";
import { useLiveRun } from "./use-live-run";

type Props = { runId: string; isLatest: boolean; onEnd: () => void };

/** A turn that may still be running. An older one is read from disk. */
export function LiveTurn({ runId, isLatest, onEnd }: Props) {
  const { state, steps, isMissing, problem } = useLiveRun(runId, onEnd);
  if (isMissing) return <SavedTurn group="chats" name={runId} isLatest={isLatest} />;
  if (!state) return <p className={problem ? "problem" : "muted"}>{problem ?? "Loading"}</p>;
  const failed = problem ?? state.error;
  const isWorking = !state.result && !failed;
  return (
    <Turn
      question={state.question}
      company={state.company}
      steps={steps}
      state={isWorking ? "working" : state.result ? "done" : "stopped"}
      isMoving={isWorking}
      seconds={state.result?.trace.seconds ?? state.seconds}
      report={state.result?.report ?? (failed ? { error: failed } : null)}
      isLatest={isLatest}
      evidence={state.result?.trace.evidence ?? []}
    />
  );
}
