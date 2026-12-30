import type { ReactNode } from "react";
import type { SavedRun } from "../api";
import { useSavedRun } from "../use-runs";
import { ReplayBar } from "../work/replay-bar";
import { useReplay } from "../work/use-replay";
import { AskAgain } from "./ask-again";
import { Conversation } from "./conversation";

type Props = { group: string; name: string; playsAtOnce?: boolean; footer?: (run: SavedRun) => ReactNode };

export function SavedChat({ group, name, playsAtOnce = false, footer }: Props) {
  const saved = useSavedRun(group, name);
  if (saved?.problem) return <p role="alert" className="problem blank">{saved.problem}</p>;
  if (!saved?.value) return <p className="muted blank">Loading</p>;
  return (
    <>
      <Replayed run={saved.value} playsAtOnce={playsAtOnce} footer={footer?.(saved.value)} />
      {!footer && <AskAgain />}
    </>
  );
}

function Replayed({ run, playsAtOnce, footer }: { run: SavedRun; playsAtOnce: boolean; footer?: ReactNode }) {
  const { report, trace } = run;
  const replay = useReplay(trace.events.length, playsAtOnce);
  const isDone = replay.shown >= replay.total;
  const seconds = isDone ? trace.seconds : trace.events[replay.shown - 1]?.seconds ?? 0;
  return (
    <Conversation
      question={run.question}
      company={run.company}
      steps={trace.events.slice(0, replay.shown)}
      isTeam={trace.events.some((step) => step.agent === "lead")}
      state={!isDone ? "working" : report.error ? "stopped" : "done"}
      isMoving={replay.isPlaying}
      seconds={seconds}
      controls={<ReplayBar replay={replay} trace={trace} />}
      report={isDone ? report : null}
      evidence={trace.evidence}
      footer={footer}
    />
  );
}
