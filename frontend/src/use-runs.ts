import { useEffect, useState } from "react";
import { describeError, load, type RunSummary, type SavedRun } from "./api";

function useLoaded<T>(path: string | null, version = 0) {
  const [loaded, setLoaded] = useState<{ path: string; value?: T; problem?: string } | null>(null);
  useEffect(() => {
    if (!path) return;
    let isCurrent = true;
    load<T>(path)
      .then((value) => isCurrent && setLoaded({ path, value }))
      .catch((error) => isCurrent && setLoaded({ path, problem: describeError(error) }));
    return () => {
      isCurrent = false;
    };
  }, [path, version]);
  return loaded?.path === path ? loaded : null;
}

export function useRunList(group: string, version = 0) {
  return useLoaded<RunSummary[]>(`/api/${group}`, version);
}

export function useSavedRun(group: string, name: string) {
  return useLoaded<SavedRun>(name ? `/api/${group}/${name}` : null);
}

export function useScores<T>() {
  return useLoaded<T>("/api/scores");
}
