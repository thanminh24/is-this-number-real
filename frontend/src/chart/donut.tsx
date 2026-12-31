import { useState, type ReactNode } from "react";
import { full, share } from "../words";
import { ChartFrame } from "./chart-frame";
import { OTHERS, type RankChart } from "./find-chart";
import { dropCents } from "./rank-bars";
import { seriesColour } from "./series";

const SLICES = 5;
const SIZE = 180;
const MIDDLE = SIZE / 2;
const RADIUS = 70;
const THICK = 32;
const ROUND = 2 * Math.PI * RADIUS;
const GAP = 2;
const SMALLEST_REST = 0.0005;

type Slice = { label: string; value: number };

/** Shares of one whole: the five largest parts, and all others together. */
export function Donut({ chart, menu }: { chart: RankChart; menu: ReactNode }) {
  const [pointed, setPointed] = useState<number | null>(null);
  const total = chart.total ?? 0;
  const slices = toSlices(chart, total);
  const starts = slices.map((_, place) => slices.slice(0, place).reduce((sum, slice) => sum + slice.value, 0) / total);
  return (
    <ChartFrame title={chart.name} menu={menu}>
      <div className="donut" onMouseLeave={() => setPointed(null)}>
        <svg viewBox={`0 0 ${SIZE} ${SIZE}`} role="img" aria-label={`${slices.length} shares of ${full(dropCents(total))}`}>
          {slices.map((slice, place) => {
            const length = (slice.value / total) * ROUND;
            return (
              <circle
                key={slice.label}
                className="slice"
                cx={MIDDLE}
                cy={MIDDLE}
                r={RADIUS}
                strokeWidth={THICK}
                stroke={seriesColour(slice.label, place)}
                strokeDasharray={`${Math.max(length - GAP, 0.5)} ${ROUND}`}
                strokeDashoffset={-starts[place] * ROUND}
                transform={`rotate(-90 ${MIDDLE} ${MIDDLE})`}
                opacity={pointed === null || pointed === place ? 1 : 0.35}
                onMouseEnter={() => setPointed(place)}
              />
            );
          })}
          <text className="donut-share" x={MIDDLE} y={MIDDLE + 7} textAnchor="middle">{share(slices[pointed ?? 0].value / total)}</text>
        </svg>
        <ul className="donut-parts">
          {slices.map((slice, place) => (
            <li key={slice.label} data-pointed={pointed === place || undefined} onMouseEnter={() => setPointed(place)}>
              <span className="swatch" style={{ background: seriesColour(slice.label, place) }} />
              <span className="rank-label" title={slice.label}>{slice.label}</span>
              <span className="numbers">{full(dropCents(slice.value))}</span>
              <span className="numbers">{share(slice.value / total)}</span>
            </li>
          ))}
        </ul>
      </div>
    </ChartFrame>
  );
}

function toSlices(chart: RankChart, total: number): Slice[] {
  const named = chart.rows.filter((row) => row.value > 0).slice(0, SLICES);
  const rest = total - named.reduce((sum, row) => sum + row.value, 0);
  return rest / total > SMALLEST_REST ? [...named, { label: OTHERS, value: rest }] : named;
}
