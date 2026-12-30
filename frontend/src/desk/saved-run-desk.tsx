import type { ReactNode } from "react";
import type { SavedRun } from "../api";
import { ReplayBar } from "../work/replay-bar";
import { useReplay } from "../work/use-replay";
import type { Area } from "./desk";
import { RunDesk } from "./run-desk";

type Props = { run: SavedRun; playsAtOnce: boolean; footer?: ReactNode; onArea: (area: Area) => void };

export function SavedRunDesk({ run, playsAtOnce, footer, onArea }: Props) {
  const { report, trace } = run;
  const replay = useReplay(trace.events.length, playsAtOnce);
  const isDone = replay.shown >= replay.total;
  return (
    <RunDesk
      question={run.question}
      steps={trace.events.slice(0, replay.shown)}
      isTeam={trace.events.some((step) => step.agent === "lead")}
      state={!isDone ? "working" : report.error ? "stopped" : "done"}
      isMoving={replay.isPlaying}
      controls={<ReplayBar replay={replay} trace={trace} />}
      report={isDone ? report : null}
      evidence={trace.evidence}
      footer={footer}
      onArea={onArea}
    />
  );
}
