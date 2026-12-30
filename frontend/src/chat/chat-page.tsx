import { AskAgain } from "./ask-again";
import { Conversation } from "./conversation";
import { SavedChat } from "./saved-chat";
import { useLiveRun } from "./use-live-run";

export function ChatPage({ runId, onEnd }: { runId: string; onEnd: () => void }) {
  const { state, steps, isMissing, problem } = useLiveRun(runId, onEnd);
  if (isMissing) return <SavedChat group="chats" name={runId} />;
  if (!state) return <p className={problem ? "problem blank" : "muted blank"}>{problem ?? "Loading"}</p>;
  const failed = problem ?? state.error;
  const isWorking = !state.result && !failed;
  return (
    <>
      <Conversation
        question={state.question}
        company={state.company}
        steps={steps}
        isTeam={state.system === "team"}
        state={isWorking ? "working" : state.result ? "done" : "stopped"}
        isMoving={isWorking}
        seconds={state.result?.trace.seconds ?? state.seconds}
        report={state.result?.report ?? null}
        evidence={state.result?.trace.evidence ?? []}
        problem={failed}
      />
      {!isWorking && <AskAgain />}
    </>
  );
}
