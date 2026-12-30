const AGENTS: Record<string, string> = {
  analyst: "Analyst",
  lead: "Lead",
  data_analyst: "Data analyst",
  data_checker: "Data checker",
  researcher: "Researcher",
};
const TOOLS: Record<string, string> = {
  query_data: "Query",
  check_loads: "Load check",
  search_documents: "Search",
  read_document: "Read",
  ask_data_analyst: "Asks the data analyst",
  ask_data_checker: "Asks the data checker",
  ask_researcher: "Asks the researcher",
  report_findings: "Reports to the lead",
  submit_report: "Gives the answer",
  submit_answer: "Gives the answer",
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
