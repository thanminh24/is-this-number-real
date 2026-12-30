export type Claim = { text: string; evidence: string[] };
export type Report = {
  verdict?: string;
  cause?: string;
  summary?: string;
  next_step?: string;
  answer?: string;
  claims?: Claim[];
  error?: string;
};
export type Step = {
  seconds: number;
  agent: string;
  kind: "said" | "called" | "got" | "failed";
  text?: string;
  tool?: string;
  call_id?: string;
  arguments?: Record<string, unknown> | null;
  evidence?: string | null;
};
export type Evidence = {
  number: string;
  agent: string;
  tool: string;
  request: Record<string, unknown>;
  result: string;
};
export type Trace = {
  seconds: number;
  input_tokens: number;
  output_tokens: number;
  events: Step[];
  evidence: Evidence[];
};
export type SavedRun = {
  name: string;
  question: string;
  report: Report;
  trace: Trace;
  score?: { truth?: string };
  right_answer?: string;
};
export type RunSummary = {
  name: string;
  title: string;
  question: string;
  system: string;
  answer: string | null;
  right: boolean | null;
  seconds: number;
};
export type LiveState = {
  events: Step[];
  result: { report: Report; trace: Trace } | null;
  error: string | null;
};
export type ScoreRow = { system: string; values: string[] };
export type ScorePart = {
  title: string;
  note: string;
  columns: string[];
  rows: ScoreRow[];
};

export async function load<T>(path: string, body?: unknown): Promise<T> {
  const options = body === undefined ? undefined : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
  const reply = await fetch(path, options).catch(() => {
    throw new Error("The server cannot be reached. Check that it is running.");
  });
  if (reply.ok) return reply.json() as Promise<T>;
  const problem = await reply.json().catch(() => ({}));
  const detail = typeof problem.detail === "string" ? problem.detail : null;
  throw new Error(detail ?? `The server answered ${reply.status}`);
}

export function describeError(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong";
}
