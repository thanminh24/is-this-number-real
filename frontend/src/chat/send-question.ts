import { load, type System } from "../api";

type Question = { text: string; system: System; upload_id: string | null; thread?: string };
type Started = { run_id: string; thread: string };

export function sendQuestion(question: Question): Promise<Started> {
  return load<Started>("/api/live", { ...question, text: question.text.trim() });
}
