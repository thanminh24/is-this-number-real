import { useState, type ReactNode } from "react";
import { full, periodName, share } from "../words";
import { ChartFrame } from "./chart-frame";
import type { GridChart } from "./find-grid";
import { EDGE, HEIGHT, isExtraLabel, labelEvery, PLOT_WIDTH, scaleUp, WIDTH } from "./plot";
import { dropCents } from "./rank-bars";
import { joinSmallRows, Legend, seriesColour } from "./series";
import { findTicks } from "./ticks";
import { ValueAxis } from "./value-axis";

const WIDEST_BAR = 44;
const GAP = 2;
const THINNEST = 0.5;

/** One bar for each stretch of time, cut into its parts. */
export function StackedBars({ chart, menu }: { chart: GridChart; menu: ReactNode }) {
  const [pointed, setPointed] = useState<{ column: number; row: number } | null>(null);
  const { columns, rows, period, name } = joinSmallRows(chart);
  const totals = columns.map((_, column) => rows.reduce((sum, row) => sum + (row.values[column] ?? 0), 0));
  const ticks = findTicks(0, Math.max(...totals));
  const y = scaleUp(ticks);
  const slot = PLOT_WIDTH / columns.length;
  const width = Math.min(WIDEST_BAR, slot - GAP);
  const below = (column: number, row: number) => rows.slice(0, row).reduce((sum, item) => sum + (item.values[column] ?? 0), 0);

  function describe() {
    if (!pointed) return null;
    const value = rows[pointed.row].values[pointed.column] ?? 0;
    const part = share(value / (totals[pointed.column] || 1));
    return `${periodName(columns[pointed.column], period)}, ${rows[pointed.row].label}: ${full(dropCents(value))} (${part})`;
  }

  return (
    <ChartFrame title={name} menu={menu} shown={describe()}>
      <Legend rows={rows} />
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={`${name}, ${columns.length} bars`} onMouseLeave={() => setPointed(null)}>
        <ValueAxis ticks={ticks} place={y} />
        {columns.map((column, place) => (
          <g key={column}>
            {rows.map((row, part) => {
              const from = below(place, part);
              const [bottom, top] = [y(from), y(from + (row.values[place] ?? 0))];
              const isPointed = pointed?.column === place && pointed.row === part;
              return bottom - top > 0 && (
                <rect
                  key={row.label}
                  x={EDGE.left + slot * (place + 0.5) - width / 2}
                  y={top}
                  width={width}
                  height={Math.max(bottom - top - GAP, THINNEST)}
                  fill={seriesColour(row.label, part)}
                  opacity={!pointed || isPointed ? 1 : 0.45}
                  onMouseEnter={() => setPointed({ column: place, row: part })}
                />
              );
            })}
            {place % labelEvery(columns.length) === 0 && (
              <text className="when" data-extra={isExtraLabel(place, columns.length)} x={EDGE.left + slot * (place + 0.5)} y={HEIGHT - 6} textAnchor="middle">{periodName(column, period)}</text>
            )}
          </g>
        ))}
      </svg>
    </ChartFrame>
  );
}
