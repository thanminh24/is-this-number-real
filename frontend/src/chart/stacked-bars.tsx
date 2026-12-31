import { useState, type ReactNode } from "react";
import { full, periodName, share } from "../words";
import { ChartFrame } from "./chart-frame";
import type { GridChart } from "./find-grid";
import { ColumnPlot, type Places } from "./plot";
import { dropCents } from "./rank-bars";
import { joinSmallRows, Legend, seriesColour } from "./series";
import { findTicks } from "./ticks";

const WIDEST_BAR = 44;
const GAP = 2;
const THINNEST = 0.5;

/** One bar for each stretch of time, cut into its parts. */
export function StackedBars({ chart, menu }: { chart: GridChart; menu: ReactNode }) {
  const [pointed, setPointed] = useState<{ column: number; row: number } | null>(null);
  const { columns, rows, period, name } = joinSmallRows(chart);
  const names = columns.map((column) => periodName(column, period));
  const sumBelow = (column: number, row: number) => rows.slice(0, row).reduce((sum, item) => sum + (item.values[column] ?? 0), 0);
  const totals = columns.map((_, column) => sumBelow(column, rows.length));

  function describe() {
    if (!pointed) return null;
    const value = rows[pointed.row].values[pointed.column] ?? 0;
    const part = share(value / (totals[pointed.column] || 1));
    return `${names[pointed.column]}, ${rows[pointed.row].label}: ${full(dropCents(value))} (${part})`;
  }

  function drawPart(column: number, row: number, { x, y, slot }: Places) {
    const from = sumBelow(column, row);
    const [bottom, top] = [y(from), y(from + (rows[row].values[column] ?? 0))];
    if (bottom <= top) return null;
    const width = Math.min(WIDEST_BAR, slot - GAP);
    const isPointed = pointed?.column === column && pointed.row === row;
    return (
      <rect
        key={`${column} ${row}`}
        x={x(column) - width / 2}
        y={top}
        width={width}
        height={Math.max(bottom - top - GAP, THINNEST)}
        fill={seriesColour(rows[row].label, row)}
        opacity={!pointed || isPointed ? 1 : 0.45}
        onMouseEnter={() => setPointed({ column, row })}
      />
    );
  }

  return (
    <ChartFrame title={name} menu={menu} shown={describe()}>
      <Legend rows={rows} />
      <ColumnPlot label={`${name}, ${columns.length} bars`} ticks={findTicks(0, Math.max(...totals))} names={names} onLeave={() => setPointed(null)}>
        {(places) => columns.map((_, column) => rows.map((__, row) => drawPart(column, row, places)))}
      </ColumnPlot>
    </ChartFrame>
  );
}
