import { useEffect, useState } from "react";

const LONGEST_STEP_MS = 600;
const LONGEST_REPLAY_MS = 25_000;

export type Replay = {
  shown: number;
  total: number;
  isPlaying: boolean;
  toggle: () => void;
  seek: (step: number) => void;
};

function prefersStillness(): boolean {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

export function useReplay(total: number, playsAtOnce: boolean): Replay {
  const starts = playsAtOnce && !prefersStillness();
  const [shown, setShown] = useState(starts ? 0 : total);
  const [isPlaying, setIsPlaying] = useState(starts);
  const isRunning = isPlaying && shown < total;

  useEffect(() => {
    if (!isRunning) return;
    const pause = Math.min(LONGEST_STEP_MS, LONGEST_REPLAY_MS / total);
    const timer = window.setTimeout(() => setShown(shown + 1), pause);
    return () => window.clearTimeout(timer);
  }, [shown, isRunning, total]);

  function toggle() {
    if (shown >= total) setShown(0);
    setIsPlaying(!isRunning);
  }
  function seek(step: number) {
    setShown(step);
    setIsPlaying(false);
  }
  return { shown, total, isPlaying: isRunning, toggle, seek };
}
