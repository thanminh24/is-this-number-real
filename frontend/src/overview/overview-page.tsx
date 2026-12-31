import { useState } from "react";
import type { Overview, OverviewWeek, Upload } from "../api";
import { RankBars } from "../chart/rank-bars";
import { TimeBars } from "../chart/time-bars";
import { useOverview } from "../use-runs";
import { compact, countOf, dayName, full, plain } from "../words";
import { Quality } from "./quality";
import { UnusualWeeks } from "./unusual-weeks";

type Props = { uploads: Upload[]; uploadId: string; onStart: () => void };

/** A first look at one data set, worked out by the program without a model. */
export function OverviewPage({ uploads, uploadId, onStart }: Props) {
  const [metric, setMetric] = useState<string | null>(null);
  const loaded = useOverview(uploadId, metric);
  const overview = loaded?.value;

  return (
    <div className="plain-page overview">
      <h1>Data overview</h1>
      <div className="overview-choice">
        <select aria-label="Data" value={uploadId} onChange={(event) => { window.location.hash = `overview/${event.target.value}`; }}>
          <option value="">Iowa sales (example)</option>
          {uploads.map((upload) => <option key={upload.upload_id} value={upload.upload_id}>{upload.name}</option>)}
        </select>
        {overview && overview.metrics.length > 1 && (
          <select aria-label="Number" value={overview.metric} onChange={(event) => setMetric(event.target.value)}>
            {overview.metrics.map((name) => <option key={name} value={name}>{plain(name)}</option>)}
          </select>
        )}
      </div>
      {loaded?.problem && <p role="alert" className="problem">{loaded.problem}</p>}
      {!loaded && <p className="muted" role="status">Looking over the data. A large table takes about ten seconds.</p>}
      {overview && <Sections overview={overview} uploadId={uploadId} onStart={onStart} />}
    </div>
  );
}

function Sections({ overview, uploadId, onStart }: { overview: Overview; uploadId: string; onStart: () => void }) {
  if (!overview.first || !overview.last) return <p className="muted">This data has no rows with a date.</p>;
  const name = plain(overview.metric);
  return (
    <>
      <dl className="key-numbers">
        <div><dt>{name}</dt><dd title={full(overview.total)}>{compact(overview.total)}</dd></div>
        <div><dt>Rows</dt><dd title={full(overview.rows)}>{compact(overview.rows)}</dd></div>
        <div><dt>First day</dt><dd>{dayName(overview.first)}</dd></div>
        <div><dt>Last day</dt><dd>{dayName(overview.last)}</dd></div>
      </dl>
      {overview.weeks.length > 1 && (
        <section>
          <TimeBars chart={weekChart(name, overview.weeks)} asked={null} odd={oddWeeks(overview.weeks)} />
          <p className="muted">Marked weeks changed more than usual, by the same rule that the agents use.</p>
          <UnusualWeeks metric={name} weeks={overview.unusual_weeks} uploadId={uploadId} onStart={onStart} />
        </section>
      )}
      <div className="overview-grid">
        {overview.parts.map((part) => (
          <section key={part.column}>
            <RankBars chart={{ name: `${name} by ${plain(part.column).toLowerCase()}`, rows: toRows(part.largest) }} />
            {part.count > part.largest.length && <p className="muted">The largest {part.largest.length} of {full(part.count)}</p>}
          </section>
        ))}
        {overview.weekdays.length > 1 && (
          <section><RankBars chart={{ name: "Average day of the week", rows: toRows(overview.weekdays) }} /></section>
        )}
        {overview.spread.length > 0 && (
          <section>
            <RankBars chart={{ name: "Number of days by daily total", rows: spreadRows(overview.spread) }} />
          </section>
        )}
      </div>
      <Quality quality={overview.quality} rows={overview.rows} />
      <p className="muted">{countOf(overview.weeks.length, "whole week", "whole weeks")} compared. No AI model was used on this page.</p>
    </>
  );
}

const toRows = (pairs: [string, number][]) => pairs.map(([label, value]) => ({ label, value }));

const spreadRows = (steps: [number, number, number][]) =>
  steps.map(([low, high, days]) => ({ label: `${compact(low)} to ${compact(high)}`, value: days }));

const oddWeeks = (weeks: OverviewWeek[]) => new Set(weeks.filter((week) => week.is_unusual).map((week) => week.date));

function weekChart(name: string, weeks: OverviewWeek[]) {
  return { evidence: "", name, isWeekly: true, period: "week", points: weeks.map(({ date, value }) => ({ date, value })) };
}
