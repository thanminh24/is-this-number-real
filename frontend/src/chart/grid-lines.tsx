import { useState, type ReactNode } from "react";
import { compact, periodName } from "../words";
import { ChartFrame } from "./chart-frame";
import type { GridChart, GridRow } from "./find-grid";
import { ColumnPlot, type Places } from "./plot";
import { joinSmallRows, Legend, seriesColour } from "./series";
import { findTicks } from "./ticks";

/** One line for each part. A line stops where there is no data. */
export function GridLines({ chart, menu }: { chart: GridChart; menu: ReactNode }) {
  const [pointed, setPointed] = useState<number | null>(null);
  const { columns, rows, period, name } = joinSmallRows(chart);
  const names = columns.map((column) => periodName(column, period));
  const values = rows.flatMap((row) => row.values).filter((value) => value !== null);
  const ticks = findTicks(Math.min(0, ...values), Math.max(0, ...values));

  function describe() {
    if (pointed === null) return null;
    const parts = rows.map((row) => `${row.label} ${row.values[pointed] === null ? "no data" : compact(row.values[pointed]!)}`);
    return `${names[pointed]}: ${parts.join(", ")}`;
  }

  return (
    <ChartFrame title={name} menu={menu} shown={describe()}>
      <Legend rows={rows} />
      <ColumnPlot label={`${name}, ${rows.length} lines`} ticks={ticks} names={names} onLeave={() => setPointed(null)} onPoint={setPointed}>
        {(places) => (
          <>
            {pointed !== null && <line className="axis" x1={places.x(pointed)} x2={places.x(pointed)} y1={places.y(ticks[0])} y2={places.y(ticks[ticks.length - 1])} />}
            {rows.map((row, place) => <path key={row.label} className="series-line" stroke={seriesColour(row.label, place)} d={linePath(row, places)} />)}
          </>
        )}
      </ColumnPlot>
    </ChartFrame>
  );
}

function linePath(row: GridRow, { x, y }: Places): string {
  return row.values
    .map((value, place) => (value === null ? "" : `${place > 0 && row.values[place - 1] !== null ? "L" : "M"}${x(place)} ${y(value)}`))
    .join("");
}
