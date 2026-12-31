import type { Step } from "../api";
import { resultLines } from "../answer/result-table";
import { countOf, describeExploration, describeMeasurement, describeQuery, isMeasurement, isQuery, requestText } from "../words";

export type Action = { step: Step; outcome?: Step; triedAgain: boolean };

function callKey(step: Step): string {
  return `${step.agent}/${step.tool}/${step.call_id}`;
}

export function describeAction({ step, outcome }: Action): string {
  if (isQuery(step.tool)) return `${describeQuery(requestText(step.arguments))}${countRows(outcome)}`;
  if (isMeasurement(step.tool) && step.arguments) return describeMeasurement(step.arguments);
  if (step.tool === "explore_data" && step.arguments) return describeExploration(step.arguments);
  const findings = step.arguments?.findings;
  if (Array.isArray(findings)) return countOf(findings.length, "finding", "findings");
  if (step.tool?.startsWith("submit_")) return "";
  return step.text ?? requestText(step.arguments);
}

function countRows(outcome?: Step): string {
  if (outcome?.kind !== "got" || !outcome.text) return "";
  return `, ${countOf(resultLines(outcome.text).length - 1, "row", "rows")}`;
}

export function listActions(steps: Step[]): Action[] {
  const outcomes = new Map(
    steps
      .filter((step) => step.call_id && step.kind !== "called")
      .map((step) => [callKey(step), step]),
  );
  return steps
    .filter((step) => step.kind === "said" || step.kind === "called" || !step.call_id)
    .map((step) => {
      const outcome = step.call_id ? outcomes.get(callKey(step)) : undefined;
      return {
        step,
        outcome,
        triedAgain: outcome?.kind === "failed" && workedLater(steps, outcome),
      };
    });
}

function workedLater(steps: Step[], failed: Step): boolean {
  return steps
    .slice(steps.indexOf(failed) + 1)
    .some((step) => step.kind === "got" && step.agent === failed.agent && step.tool === failed.tool);
}
