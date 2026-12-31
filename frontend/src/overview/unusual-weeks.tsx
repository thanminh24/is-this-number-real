import { useState } from "react";
import { describeError, type OverviewWeek } from "../api";
import { sendQuestion } from "../chat/send-question";
import { compact, dayName, longDay, percent } from "../words";

type Props = { metric: string; weeks: OverviewWeek[]; uploadId: string; onStart: () => void };

/** The weeks that moved furthest outside the usual range, each with a way to ask why. */
export function UnusualWeeks({ metric, weeks, uploadId, onStart }: Props) {
  const [isSending, setIsSending] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  if (weeks.length === 0) return <p>No week stands out.</p>;

  async function ask(week: OverviewWeek) {
    setIsSending(true);
    const text = `Why did ${metric.toLowerCase()} change in the week of Monday ${longDay(week.date)}?`;
    try {
      const { thread } = await sendQuestion({ text, upload_id: uploadId || null });
      onStart();
      window.location.hash = `chat/${thread}`;
    } catch (error) {
      setProblem(describeError(error));
      setIsSending(false);
    }
  }

  return (
    <>
      <h2>Weeks that stand out most</h2>
      <ul className="unusual-weeks">
        {weeks.map((week) => (
          <li key={week.date}>
            <span>Week of {dayName(week.date)}</span>
            <span className="numbers">{compact(week.value)}</span>
            <span className="numbers"><strong>{percent(week.change!.change)}</strong></span>
            <span className="muted usual">usually {percent(week.change!.low)} to {percent(week.change!.high)}</span>
            <button type="button" disabled={isSending} onClick={() => ask(week)} aria-label={`Ask why the week of ${dayName(week.date)} changed`}>Ask why</button>
          </li>
        ))}
      </ul>
      {problem && <p role="alert" className="problem">{problem}</p>}
    </>
  );
}
