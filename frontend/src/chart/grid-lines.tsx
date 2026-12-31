import { useState, type ReactNode } from "react";
import { compact, periodName } from "../words";
import { ChartFrame } from "./chart-frame";
import type { GridChart, GridRow } from "./find-grid";
import { EDGE, HEIGHT, isExtraLabel, labelEvery, PLOT_WIDTH, scaleUp, WIDTH } from "./plot";
import { joinSmallRows, Legend, seriesColour } from "./series";
import { findTicks } from "./ticks";
import { ValueAxis } from "./value-axis";

/** One line for each part. A line stops where there is no data. */
export function GridLines({ chart, menu }: { chart: GridChart; menu: ReactNode }) {
  const [pointed, setPointed] = useState<number | null>(null);
  const { columns, rows, period, name } = joinSmallRows(chart);
  const values = rows.flatMap((row) => row.values).filter((value) => value !== null);
  const ticks = findTicks(Math.min(0, ...values), Math.max(0, ...values));
  const y = scaleUp(ticks);
  const slot = PLOT_WIDTH / columns.length;
  const middle = (place: number) => EDGE.left + slot * (place + 0.5);

  function describe() {
    if (pointed === null) return null;
    const parts = rows.map((row) => `${row.label} ${row.values[pointed] === null ? "no data" : compact(row.values[pointed]!)}`);
    return `${periodName(columns[pointed], period)}: ${parts.join(", ")}`;
  }

  return (
    <ChartFrame title={name} menu={menu} shown={describe()}>
      <Legend rows={rows} />
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={`${name}, ${rows.length} lines`} onMouseLeave={() => setPointed(null)}>
        <ValueAxis ticks={ticks} place={y} />
        {pointed !== null && <line className="axis" x1={middle(pointed)} x2={middle(pointed)} y1={EDGE.top} y2={HEIGHT - EDGE.bottom} />}
        {rows.map((row, place) => (
          <path key={row.label} className="series-line" stroke={seriesColour(row.label, place)} d={linePath(row, middle, y)} />
        ))}
        {columns.map((column, place) => (
          <g key={column} onMouseEnter={() => setPointed(place)}>
            <rect className="hit" x={EDGE.left + slot * place} y={EDGE.top} width={slot} height={HEIGHT - EDGE.top - EDGE.bottom} />
            {place % labelEvery(columns.length) === 0 && (
              <text className="when" data-extra={isExtraLabel(place, columns.length)} x={middle(place)} y={HEIGHT - 6} textAnchor="middle">{periodName(column, period)}</text>
            )}
          </g>
        ))}
      </svg>
    </ChartFrame>
  );
}

function linePath(row: GridRow, x: (place: number) => number, y: (value: number) => number): string {
  return row.values
    .map((value, place) => (value === null ? "" : `${place > 0 && row.values[place - 1] !== null ? "L" : "M"}${x(place)} ${y(value)}`))
    .join("");
}
