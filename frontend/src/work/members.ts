import { agentName, countOf, toolName } from "../words";
import { describeAction, type Action } from "./actions";

export type RunState = "working" | "done" | "stopped";
export type Member = {
  name: string;
  state: "working" | "waiting" | "done" | "stopped" | "idle";
  status: string;
  counts: string;
  activity: string;
};

const SPECIALISTS = ["data_analyst", "data_checker", "researcher"];
const COUNTED = [
  { tools: ["query_data", "check_loads", "measure_change", "check_days"], one: "lookup", many: "lookups" },
  { tools: ["search_documents"], one: "search", many: "searches" },
  { tools: ["read_document"], one: "note read", many: "notes read" },
  { tools: SPECIALISTS.map((name) => `ask_${name}`), one: "handover", many: "handovers" },
];

export function listMembers(actions: Action[], runState: RunState): Member[] {
  const names = findNames(actions);
  return names.map((name) => {
    const own = actions.filter((action) => action.step.agent === name);
    return { name, counts: countWork(own), activity: findActivity(own), ...findState(name, own, actions, runState) };
  });
}

/** Small talk needs no agent, so there is nobody to show. The one who answers comes first. */
function findNames(actions: Action[]): string[] {
  const isAtWork = (name: string) => actions.some((action) => action.step.agent === name);
  if (isAtWork("lead")) return ["lead", ...SPECIALISTS];
  return ["analyst", ...SPECIALISTS].filter(isAtWork);
}

/** The researcher may read the rules before the one who answers starts. */
function hasHandedOver(name: string, all: Action[]): boolean {
  const last = all.map((action) => action.step.agent).lastIndexOf(name);
  return all.slice(last + 1).some((action) => action.step.agent !== name);
}

function findActivity(own: Action[]): string {
  const called = own.filter((action) => action.step.kind === "called");
  const latest = called[called.length - 1];
  return latest ? `${toolName(latest.step.tool ?? "")} ${describeAction(latest)}` : "";
}

function countWork(own: Action[]): string {
  const counts = COUNTED.map(({ tools, one, many }) => {
    const count = own.filter((action) => tools.includes(action.step.tool ?? "")).length;
    return count > 0 && countOf(count, one, many);
  });
  const failed = own.filter((action) => action.outcome?.kind === "failed").length;
  return [...counts, failed > 0 && `${failed} failed`].filter(Boolean).join(", ");
}

function findState(name: string, own: Action[], all: Action[], runState: RunState): Pick<Member, "state" | "status"> {
  const tasks = all.filter((action) => action.step.tool === `ask_${name}`);
  const isSpecialist = SPECIALISTS.includes(name);
  if (isSpecialist && own.length === 0 && tasks.length === 0) {
    return { state: "idle", status: runState === "working" ? "Not asked yet" : "Not needed" };
  }
  if (runState === "stopped") return { state: "stopped", status: "Stopped" };
  const isFinished = tasks.length > 0 ? tasks.every((task) => task.outcome) : hasHandedOver(name, all);
  if (runState === "done" || (isSpecialist && isFinished)) {
    return { state: "done", status: "Done" };
  }
  const open = own.filter((action) => action.step.kind === "called" && !action.outcome);
  const helpers = open
    .map((action) => action.step.tool ?? "")
    .filter((tool) => tool.startsWith("ask_"))
    .map((tool) => agentName(tool.slice(4)).toLowerCase());
  if (helpers.length > 0) {
    return { state: "waiting", status: `Waiting for ${helpers.length === 1 ? `the ${helpers[0]}` : "the team"}` };
  }
  const tool = open[0]?.step.tool;
  return { state: "working", status: `Working: ${tool ? toolName(tool).toLowerCase() : "thinking"}` };
}
