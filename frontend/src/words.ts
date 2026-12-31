const AGENTS: Record<string, string> = {
  analyst: "Analyst",
  lead: "Lead",
  data_analyst: "Data analyst",
  data_checker: "Data checker",
  researcher: "Researcher",
};
const TOOLS: Record<string, string> = {
  query_data: "Looks up",
  explore_data: "Looks over",
  check_loads: "Checks the loads",
  check_days: "Checks each day of",
  measure_change: "Measures",
  search_documents: "Searches",
  read_document: "Reads",
  ask_data_analyst: "Asks the data analyst",
  ask_data_checker: "Asks the data checker",
  ask_researcher: "Asks the researcher",
  report_findings: "Reports back",
  submit_report: "Gives the answer",
  submit_answer: "Gives the answer",
  submit_reply: "Gives the answer",
};
const VERDICTS: Record<string, string> = {
  business: "Real business change",
  data: "Data problem",
  normal: "Normal variation",
  not_enough_evidence: "Not enough evidence",
};
const CAUSES: Record<string, string> = {
  customer_stopped: "One store stopped buying",
  price_change: "Prices changed",
  out_of_stock: "A product was not available",
  promotion_ended: "A promotion ended",
  local_event: "Something in one area closed many stores",
  delivery_problem: "Orders could not be delivered",
  incomplete_load: "Part of a day was not loaded",
  repeated_load: "A day is in the data more than once",
  late_load: "One or more whole days are not loaded yet",
  missing_group: "A whole county, supplier or category is missing",
  wrong_currency: "Amounts are in the wrong currency",
  returns_error: "Returns were counted as sales",
};

export function plain(name: string): string {
  const words = name.replace(/_/g, " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

export const agentName = (name: string) => AGENTS[name] ?? plain(name);
export const toolName = (name: string) => TOOLS[name] ?? plain(name);
export const verdictName = (name: string) => VERDICTS[name] ?? name;
export const causeName = (name: string) => CAUSES[name] ?? plain(name);

export function countOf(count: number, one: string, many: string): string {
  return `${count} ${count === 1 ? one : many}`;
}

export const isQuery = (tool = "") => ["query_data", "check_loads"].includes(tool);

export const isMeasurement = (tool = "") => ["measure_change", "check_days"].includes(tool);

/** Say what was measured, such as "sales, county POLK, week of 17 November 2025". */
export function describeMeasurement(request: Record<string, unknown>): string {
  const { metric, column, value, week } = request;
  const isNamed = String(value).toLowerCase().startsWith(String(column));
  const part = column === "all" ? "" : `, ${isNamed ? value : `${column} ${value}`}`;
  return `${plain(String(metric)).toLowerCase()}${part}, week of ${dayName(String(week))}`;
}

const EXPLORED: Record<string, string> = {
  weeks: "per week",
  weekdays: "on an average day of the week",
  weekdays_over_time: "on an average day, by weekday over time",
  weekday_spread: "per day, by weekday",
  usual_days: "per day",
  quality: "faults in the data",
};

/** Say what the program looked over, such as "sales by county". */
export function describeExploration(request: Record<string, unknown>): string {
  const metric = plain(String(request.metric)).toLowerCase();
  const view = String(request.view);
  const column = plain(String(request.column)).toLowerCase();
  if (view === "parts") return `${metric} by ${column}`;
  if (view === "parts_over_time") return `${metric} by ${column} over time`;
  return `${metric} ${EXPLORED[view] ?? plain(view).toLowerCase()}`;
}

const TABLE = /\b(?:from|join)\s+(?:\w+\.)?"?(\w+)"?/gi;
const TEMPORARY = /(?:\bwith|,)\s+(\w+)\s+as\s*\(/gi;

/** Say what a query is about, for people who do not read SQL. */
export function describeQuery(query: string): string {
  const names = (pattern: RegExp) => [...query.matchAll(pattern)].map((match) => match[1]);
  const temporary = new Set(names(TEMPORARY));
  const tables = new Set(names(TABLE).filter((name) => !temporary.has(name)));
  const about = [...tables].map((name) => name.replace(/_/g, " ")).join(" and ") || "the tables";
  const span = /date_trunc\('(\w+)'/i.exec(query)?.[1];
  const group = /group\s+by\s+(?:\w+\.)?"?([a-z_]\w*)"?(?!\w*\()/i.exec(query)?.[1];
  const by = span ?? (group && group.toLowerCase() !== "date_trunc" ? group : undefined);
  return by ? `${about} by ${by.replace(/_/g, " ")}` : about;
}

const COMPACT = new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 });
const FULL = new Intl.NumberFormat("en", { maximumFractionDigits: 2 });
export const compact = (value: number) => COMPACT.format(value);
export const full = (value: number) => FULL.format(value);

export function dayName(date: string, isShort = false): string {
  const year = isShort ? undefined : "numeric";
  return new Date(date).toLocaleDateString("en-GB", { day: "numeric", month: "short", year, timeZone: "UTC" });
}

/** The full date, such as 17 November 2025, as the agents write it. */
export function longDay(date: string): string {
  return new Date(date).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
}

export function percent(share: number): string {
  return `${share > 0 ? "+" : ""}${Math.round(share * 100)}%`;
}

/** A part of a whole, such as 16% or less than 1%. */
export function share(part: number): string {
  return part > 0 && part < 0.01 ? "<1%" : `${Math.round(part * 100)}%`;
}

/** Name a stretch of time by its first day, such as "Mar 2025". Without a period it is a name already. */
export function periodName(start: string, period: string | null): string {
  if (!period) return start;
  const [year, month] = start.split("-");
  if (period === "year") return year;
  if (period === "quarter") return `Q${Math.ceil(Number(month) / 3)} ${year}`;
  if (period === "month") return new Date(start).toLocaleDateString("en-GB", { month: "short", year: "numeric", timeZone: "UTC" });
  return dayName(start);
}

export function shorten(text: string, longest: number): string {
  return text.length > longest ? `${text.slice(0, longest).trimEnd()}...` : text;
}

export function duration(seconds: number): string {
  const whole = Math.round(seconds);
  return whole < 60 ? `${whole} s` : `${Math.floor(whole / 60)} min ${whole % 60} s`;
}

export function requestText(request?: Record<string, unknown> | null): string {
  return Object.values(request ?? {})
    .map((value) => (typeof value === "string" ? value : JSON.stringify(value, null, 2)))
    .join("\n");
}
