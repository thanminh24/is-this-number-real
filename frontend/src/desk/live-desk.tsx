import type { Area } from "./desk";
import { EmptyDesk } from "./desk";
import { QuestionForm } from "./question-form";
import { RunDesk } from "./run-desk";
import type { LiveRun } from "./use-live-run";

export function LiveDesk({ live, onArea }: { live: LiveRun; onArea: (area: Area) => void }) {
  const { progress, isWorking } = live;
  if (!progress) return <EmptyDesk><QuestionForm onAsk={live.ask} /></EmptyDesk>;
  const { question, steps, result, problem } = progress;
  return (
    <RunDesk
      question={question.text}
      steps={steps}
      isTeam={question.system === "team"}
      state={isWorking ? "working" : result ? "done" : "stopped"}
      isMoving={isWorking}
      controls={
        <div className="replay-bar">
          <button type="button" onClick={live.clear} disabled={isWorking}>Ask another</button>
          <span className="muted" role="status">{isWorking ? "Working. This usually takes one to three minutes." : ""}</span>
        </div>
      }
      report={result?.report ?? null}
      evidence={result?.trace.evidence ?? []}
      problem={problem}
      onArea={onArea}
    />
  );
}
