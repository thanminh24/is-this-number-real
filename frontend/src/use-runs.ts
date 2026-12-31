import { useEffect, useState } from "react";
import { describeError, load, type CurrentRun, type Overview, type RunSummary, type SavedRun } from "./api";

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

/** The question that the agents work on now, if any. */
export function useCurrentRun(version: number): CurrentRun | null {
  return useLoaded<CurrentRun | null>("/api/live", version)?.value ?? null;
}

export function useSavedRun(group: string, name: string) {
  return useLoaded<SavedRun>(name ? `/api/${group}/${name}` : null);
}

/** Whether the server was started with the test pages, which a customer never sees. */
export function useShowsTests(): boolean {
  return useLoaded<{ shows_tests: boolean }>("/api/health")?.value?.shows_tests ?? false;
}

export function useScores<T>() {
  return useLoaded<T>("/api/scores");
}

export function useOverview(uploadId: string, metric: string | null) {
  const asked = new URLSearchParams();
  if (uploadId) asked.set("upload_id", uploadId);
  if (metric) asked.set("metric", metric);
  return useLoaded<Overview>(`/api/overview?${asked}`);
}
