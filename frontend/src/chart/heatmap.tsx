import { useState, type ReactNode } from "react";
import { compact, full, periodName } from "../words";
import { ChartFrame } from "./chart-frame";
import { OTHERS } from "./find-chart";
import type { GridChart } from "./find-grid";
import { isExtraLabel, labelEvery } from "./plot";
import { dropCents } from "./rank-bars";

/** One blue from light to dark, so that darker always means more. */
const STEPS = ["#cce3fd", "#b6d5f8", "#9dc8f7", "#84b9f3", "#6aabf1", "#519ced", "#338ced", "#257de0", "#2370cd", "#1b64be", "#1757ac", "#0f4a96", "#0e3d7e"];

/** A colour for each value, for two sides at once, such as weekday and month.
 * All others together would drown the named parts, so they are left out. */
export function Heatmap({ chart, menu }: { chart: GridChart; menu: ReactNode }) {
  const [pointed, setPointed] = useState<{ row: number; column: number } | null>(null);
  const { columns, period, name } = chart;
  const rows = chart.rows.filter((row) => row.label !== OTHERS);
  const values = rows.flatMap((row) => row.values).filter((value) => value !== null);
  const [lowest, highest] = [Math.min(...values), Math.max(...values)];
  const every = labelEvery(columns.length);
  const colour = (value: number) => STEPS[Math.round(((value - lowest) / (highest - lowest || 1)) * (STEPS.length - 1))];

  function describe() {
    if (!pointed) return null;
    const value = rows[pointed.row].values[pointed.column];
    return `${rows[pointed.row].label}, ${periodName(columns[pointed.column], period)}: ${value === null ? "no data" : full(dropCents(value))}`;
  }

  return (
    <ChartFrame title={name} menu={menu} shown={describe()}>
      <div className="heatmap" role="img" aria-label={`${name}, from ${compact(lowest)} to ${compact(highest)}`} style={{ gridTemplateColumns: `fit-content(35%) repeat(${columns.length}, minmax(0, 1fr))` }} onMouseLeave={() => setPointed(null)}>
        {rows.map((row, line) => [
          <span key={row.label} className="rank-label" title={row.label}>{row.label}</span>,
          ...row.values.map((value, place) => (
            <span
              key={`${row.label} ${place}`}
              className="cell"
              style={{ background: value === null ? undefined : colour(value) }}
              onMouseEnter={() => setPointed({ row: line, column: place })}
            />
          )),
        ])}
        <span />
        {columns.map((column, place) => place % every === 0 && (
          <span key={column} className="when" data-extra={isExtraLabel(place, columns.length)} style={{ gridColumn: `${place + 2} / span ${Math.min(every, columns.length - place)}` }}>{periodName(column, period)}</span>
        ))}
      </div>
      <p className="heat-legend numbers">
        {compact(lowest)}<span style={{ background: `linear-gradient(to right, ${STEPS.join(", ")})` }} />{compact(highest)}
        {rows.some((row) => row.values.includes(null)) && <><span className="cell" />No data</>}
      </p>
    </ChartFrame>
  );
}
