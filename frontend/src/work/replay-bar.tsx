import type { Trace } from "../api";
import type { Replay } from "./use-replay";

export function ReplayBar({ replay, trace }: { replay: Replay; trace: Trace }) {
  const { shown, total, isPlaying, toggle, seek } = replay;
  const isDone = shown >= total;
  const seconds = isDone ? trace.seconds : trace.events[shown - 1]?.seconds ?? 0;
  return (
    <div className="replay-bar">
      <button type="button" onClick={toggle}>{isPlaying ? "Pause" : isDone ? "Replay" : "Play"}</button>
      <button type="button" onClick={() => seek(total)} disabled={isDone}>Skip to end</button>
      <input
        type="range"
        aria-label="Replay position"
        min={0}
        max={total}
        value={shown}
        onChange={(event) => seek(Number(event.target.value))}
      />
      <span className="muted numbers">{Math.round(seconds)} of {Math.round(trace.seconds)} s</span>
    </div>
  );
}
