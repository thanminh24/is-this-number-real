import { useState } from "react";
import { compact, full } from "../words";
import type { ScatterChart } from "./find-chart";
import { findTicks } from "./ticks";

const WIDTH = 720;
const HEIGHT = 300;
const EDGE = { top: 12, right: 16, bottom: 40, left: 56 };

/** One dot for each row, to see whether two numbers move together. */
export function ScatterPlot({ chart }: { chart: ScatterChart }) {
  const [pointed, setPointed] = useState<number | null>(null);
  const across = scale(chart.dots.map((dot) => dot.x), EDGE.left, WIDTH - EDGE.right);
  const up = scale(chart.dots.map((dot) => dot.y), HEIGHT - EDGE.bottom, EDGE.top);
  const shown = pointed === null ? null : chart.dots[pointed];
  return (
    <figure className="chart">
      <figcaption>
        <strong>{chart.yName} against {chart.xName.toLowerCase()}</strong>
        <span className="numbers">{shown && `${shown.label}: ${full(shown.x)}, ${full(shown.y)}`}</span>
      </figcaption>
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={`${chart.dots.length} dots`} onMouseLeave={() => setPointed(null)}>
        {up.ticks.map((tick) => (
          <g key={tick}>
            <line className="grid" x1={EDGE.left} x2={WIDTH - EDGE.right} y1={up.place(tick)} y2={up.place(tick)} />
            <text x={EDGE.left - 8} y={up.place(tick) + 4} textAnchor="end">{compact(tick)}</text>
          </g>
        ))}
        {across.ticks.map((tick) => (
          <text key={tick} x={across.place(tick)} y={HEIGHT - EDGE.bottom + 16} textAnchor="middle">{compact(tick)}</text>
        ))}
        <text x={(EDGE.left + WIDTH) / 2} y={HEIGHT - 4} textAnchor="middle">{chart.xName}</text>
        {chart.dots.map((dot, place) => (
          <circle key={place} className="dot" cx={across.place(dot.x)} cy={up.place(dot.y)} r={pointed === place ? 7 : 5} onMouseEnter={() => setPointed(place)} />
        ))}
      </svg>
    </figure>
  );
}

function scale(values: number[], start: number, end: number) {
  const ticks = findTicks(Math.min(...values), Math.max(...values));
  const [low, high] = [ticks[0], ticks[ticks.length - 1]];
  return { ticks, place: (value: number) => start + ((value - low) / (high - low)) * (end - start) };
}
