import { useState } from "react";
import { compact, dayName, full } from "../words";
import { isAsked, type TimeChart } from "./find-chart";

const WIDTH = 720;
const HEIGHT = 220;
const EDGE = { top: 22, right: 4, bottom: 24, left: 56 };
const WIDEST_BAR = 44;
const CORNER = 4;
const GAP = 2;
const MOST_LABELS = 6;
const MOST_BARS = 90;
const LABEL_WIDTH = 40;

export function TimeBars({ chart, asked }: { chart: TimeChart; asked: string | null }) {
  const { points } = chart;
  const [pointed, setPointed] = useState<number | null>(null);
  const highest = Math.max(0, ...points.map((point) => point.value));
  const lowest = Math.min(0, ...points.map((point) => point.value));
  const ticks = findTicks(lowest, highest);
  const [bottom, top] = [ticks[0], ticks[ticks.length - 1]];
  const plotHeight = HEIGHT - EDGE.top - EDGE.bottom;
  const slot = (WIDTH - EDGE.left - EDGE.right) / points.length;
  const barWidth = Math.min(WIDEST_BAR, slot - GAP);
  const y = (value: number) => EDGE.top + ((top - value) / (top - bottom)) * plotHeight;
  const middle = (place: number) => EDGE.left + slot * (place + 0.5);
  const labelEvery = Math.ceil(points.length / MOST_LABELS);
  const marked = points.findIndex((point) => isAsked(chart, point.date, asked));
  const shown = points[pointed ?? (chart.isWeekly ? marked : -1)];
  const isLine = points.length > MOST_BARS;
  const when = chart.isWeekly ? "Week of " : "";

  return (
    <figure className="chart" data-plain={marked < 0 || undefined}>
      <figcaption>
        <strong>{titleOf(chart)}</strong>
        <span className="numbers">{shown ? `${when}${dayName(shown.date)}: ${full(shown.value)}` : ""}</span>
      </figcaption>
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={`${chart.name}, ${points.length} values`} onMouseLeave={() => setPointed(null)}>
        {ticks.map((tick) => (
          <g key={tick}>
            <line className={tick === 0 ? "axis" : "grid"} x1={EDGE.left} x2={WIDTH - EDGE.right} y1={y(tick)} y2={y(tick)} />
            <text x={EDGE.left - 8} y={y(tick) + 4} textAnchor="end">{compact(tick)}</text>
          </g>
        ))}
        {points.map((point, place) => (
          <g key={point.date} onMouseEnter={() => setPointed(place)} data-asked={isAsked(chart, point.date, asked) || undefined} data-pointed={pointed === place || undefined}>
            <rect className="hit" x={EDGE.left + slot * place} y={EDGE.top} width={slot} height={plotHeight} />
            {!isLine && <path className="bar" d={barPath(middle(place) - barWidth / 2, barWidth, y(0), y(point.value))} />}
            {isLine && pointed === place && <circle className="dot" cx={middle(place)} cy={y(point.value)} r={4} />}
            {place % labelEvery === 0 && <text className="when" x={middle(place)} y={HEIGHT - 6} textAnchor="middle">{dayName(point.date, true)}</text>}
          </g>
        ))}
        {isLine && <polyline className="line" points={points.map((point, place) => `${middle(place)},${y(point.value)}`).join(" ")} />}
        {chart.isWeekly && marked >= 0 && slot >= LABEL_WIDTH && (
          <text className="value" x={middle(marked)} y={y(Math.max(0, points[marked].value)) - 7} textAnchor="middle">{compact(points[marked].value)}</text>
        )}
      </svg>
    </figure>
  );
}

function titleOf(chart: TimeChart): string {
  const saysIt = /\b(week|day|dai|month|quarter|year)/i.test(chart.name);
  return saysIt || !chart.period ? chart.name : `${chart.name} per ${chart.period}`;
}

/** Round only the end of the bar, not the side on the axis. */
function barPath(left: number, width: number, zero: number, end: number): string {
  const corner = Math.min(CORNER, width / 2, Math.abs(end - zero));
  const inner = end < zero ? end + corner : end - corner;
  const right = left + width;
  return `M${left} ${zero}V${inner}Q${left} ${end} ${left + corner} ${end}H${right - corner}Q${right} ${end} ${right} ${inner}V${zero}Z`;
}

function findTicks(lowest: number, highest: number): number[] {
  const range = highest - lowest || 1;
  const power = 10 ** Math.floor(Math.log10(range / 3));
  const step = [1, 2, 5, 10].map((size) => size * power).find((size) => range / size <= 4)!;
  const first = Math.floor(lowest / step);
  const last = Math.max(first + 1, Math.ceil(highest / step));
  return Array.from({ length: last - first + 1 }, (_, place) => (first + place) * step);
}
