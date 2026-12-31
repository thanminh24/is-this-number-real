export type Claim = { text: string; evidence: string[] };
export type ChartKind = "time" | "ranking" | "in_order" | "share" | "mix" | "spread" | "heatmap" | "scatter";
export type Report = {
  verdict?: string;
  cause?: string;
  summary?: string;
  next_step?: string;
  answer?: string;
  text?: string;
  /** Only in chats saved before an answer could have several graphs. */
  chart?: string;
  charts?: { evidence: string; kind: ChartKind }[];
  queries?: { number: string; text: string }[];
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
  company?: string;
  question: string;
  report: Report;
  trace: Trace;
  score?: { truth?: string };
  right_answer?: string;
};
export type RunSummary = {
  name: string;
  thread: string;
  upload_id: string | null;
  title: string;
  question: string;
  answer: string | null;
  right: boolean | null;
  seconds: number;
};
export type LiveState = {
  question: string;
  company: string;
  seconds: number;
  events: Step[];
  result: { report: Report; trace: Trace } | null;
  error: string | null;
};
export type CurrentRun = { run_id: string; thread: string; question: string };
export type Column = { name: string; kind: "date" | "number" | "text"; date_orders: string[] };
export type FoundTable = {
  upload_id: string;
  file_name: string;
  row_count: number;
  columns: Column[];
  sample: string[][];
};
export type Upload = { upload_id: string; name: string; notes: string[] };
export type OverviewWeek = {
  date: string;
  value: number;
  change: { change: number; low: number; high: number } | null;
  is_unusual: boolean;
};
/** The data of one graph. The program sends only those that suit the data set. */
export type OverviewGraph =
  | { shape: "parts"; column: string; count: number; rows: [string, number][]; total: number | null }
  | { shape: "mix" | "calendar"; column: string | null; period: string; columns: string[]; rows: [string, (number | null)[]][] }
  | { shape: "spread"; rows: [string, number[]][] }
  | { shape: "weekdays"; rows: [string, number][] }
  | { shape: "steps"; rows: [number, number, number][] };
export type Overview = {
  company: string;
  metrics: string[];
  metric: string;
  rows: number;
  total: number;
  first: string | null;
  last: string | null;
  weeks: OverviewWeek[];
  unusual_weeks: OverviewWeek[];
  graphs: OverviewGraph[];
  quality: {
    empty: Record<string, number>;
    copies: number | null;
    odd_day_count: number;
    odd_days: { day: string; rows: number; usual_rows: number }[];
  };
};
export type ScoreRow = { system: string; values: string[] };
export type ScorePart = {
  title: string;
  note: string;
  columns: string[];
  rows: ScoreRow[];
};

const NOT_FOUND = 404;

export class MissingError extends Error {}

export function load<T>(path: string, body?: unknown): Promise<T> {
  if (body === undefined) return request<T>(path);
  const headers = { "Content-Type": "application/json" };
  return request<T>(path, { method: "POST", headers, body: JSON.stringify(body) });
}

export function renameChat(thread: string, title: string): Promise<RunSummary[]> {
  const headers = { "Content-Type": "application/json" };
  return request(`/api/chats/${thread}`, { method: "PATCH", headers, body: JSON.stringify({ title }) });
}

export const deleteChat = (thread: string) => request<RunSummary[]>(`/api/chats/${thread}`, { method: "DELETE" });

export function sendFile<T>(path: string, file: File): Promise<T> {
  const headers = { "Content-Type": "application/octet-stream" };
  const address = `${path}?file_name=${encodeURIComponent(file.name)}`;
  return request<T>(address, { method: "POST", headers, body: file });
}

export const removeUpload = (id: string) => request<Upload[]>(`/api/uploads/${id}`, { method: "DELETE" });

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const reply = await fetch(path, options).catch(() => {
    throw new Error("The server cannot be reached. Check that it is running.");
  });
  if (reply.ok) return reply.json() as Promise<T>;
  const problem = await reply.json().catch(() => ({}));
  const detail = typeof problem.detail === "string" ? problem.detail : null;
  if (reply.status === NOT_FOUND) throw new MissingError(detail ?? "Not found");
  throw new Error(detail ?? `The server answered ${reply.status}`);
}

export function describeError(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong";
}
