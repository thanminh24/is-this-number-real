import type { ReactNode } from "react";
import type { SavedRun } from "../api";
import { useSavedRun } from "../use-runs";
import { ReplayBar } from "../work/replay-bar";
import { useReplay } from "../work/use-replay";
import { AskAgain } from "./ask-again";
import { Turn } from "./turn";

type Props = { group: string; name: string; playsAtOnce?: boolean; footer?: (run: SavedRun) => ReactNode; isLatest?: boolean };

/** A page with one saved run: an example, or a run to review. */
export function SavedChat(props: Props) {
  return (
    <>
      <div className="chat-scroll"><div className="chat"><SavedTurn {...props} /></div></div>
      {!props.footer && <AskAgain />}
    </>
  );
}

export function SavedTurn({ group, name, playsAtOnce = false, footer, isLatest }: Props) {
  const saved = useSavedRun(group, name);
  if (saved?.problem) return <p role="alert" className="problem">{saved.problem}</p>;
  if (!saved?.value) return <p className="muted">Loading</p>;
  return <Replayed run={saved.value} playsAtOnce={playsAtOnce} footer={footer?.(saved.value)} isLatest={isLatest} />;
}

type ReplayedProps = { run: SavedRun; playsAtOnce: boolean; footer?: ReactNode; isLatest?: boolean };

function Replayed({ run, playsAtOnce, footer, isLatest }: ReplayedProps) {
  const { report, trace } = run;
  const replay = useReplay(trace.events.length, playsAtOnce);
  const isDone = replay.shown >= replay.total;
  const seconds = isDone ? trace.seconds : trace.events[replay.shown - 1]?.seconds ?? 0;
  return (
    <Turn
      question={run.question}
      company={run.company}
      steps={trace.events.slice(0, replay.shown)}
      state={!isDone ? "working" : report.error ? "stopped" : "done"}
      isMoving={replay.isPlaying}
      seconds={seconds}
      controls={<ReplayBar replay={replay} trace={trace} />}
      report={isDone ? report : null}
      evidence={trace.evidence}
      footer={footer}
      isLatest={isLatest}
    />
  );
}
