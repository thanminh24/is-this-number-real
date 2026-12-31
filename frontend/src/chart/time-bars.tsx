import { useState, type ReactNode } from "react";
import { compact, dayName, full } from "../words";
import { ChartFrame } from "./chart-frame";
import { isAsked, type TimeChart } from "./find-chart";
import { ColumnPlot } from "./plot";
import { findTicks } from "./ticks";

const WIDEST_BAR = 44;
const CORNER = 4;
const GAP = 2;
const LABEL_WIDTH = 40;

type Props = { chart: TimeChart; asked: string | null; odd?: Set<string>; isLine?: boolean; menu?: ReactNode };

/** Bars or a line over time. Odd dates are marked. */
export function TimeBars({ chart, asked, odd, isLine, menu }: Props) {
  const { points, isWeekly } = chart;
  const [pointed, setPointed] = useState<number | null>(null);
  const values = points.map((point) => point.value);
  const marked = points.findIndex((point) => isAsked(chart, point.date, asked));
  const shown = points[pointed ?? (isWeekly ? marked : -1)];
  const isMarked = (date: string) => isAsked(chart, date, asked) || odd?.has(date);

  return (
    <ChartFrame title={titleOf(chart)} menu={menu} isPlain={marked < 0 && !odd} shown={shown ? `${isWeekly ? "Week of " : ""}${dayName(shown.date)}: ${full(shown.value)}` : null}>
      <ColumnPlot label={`${chart.name}, ${points.length} values`} ticks={findTicks(Math.min(0, ...values), Math.max(0, ...values))} names={points.map((point) => dayName(point.date, true))} onLeave={() => setPointed(null)} onPoint={setPointed}>
        {({ x, y, slot }) => {
          const width = Math.min(WIDEST_BAR, slot - GAP);
          return (
            <>
              {isLine && <polyline className="line" points={points.map((point, place) => `${x(place)},${y(point.value)}`).join(" ")} />}
              {points.map((point, place) => (
                <g key={point.date} data-asked={isMarked(point.date) || undefined} data-pointed={pointed === place || undefined}>
                  {!isLine && <path className="bar" d={barPath(x(place) - width / 2, width, y(0), y(point.value))} />}
                  {isLine && (pointed === place || isMarked(point.date)) && <circle className="dot" cx={x(place)} cy={y(point.value)} r={4} />}
                </g>
              ))}
              {isWeekly && marked >= 0 && slot >= LABEL_WIDTH && (
                <text className="value" x={x(marked)} y={y(Math.max(0, values[marked])) - 7} textAnchor="middle">{compact(values[marked])}</text>
              )}
            </>
          );
        }}
      </ColumnPlot>
    </ChartFrame>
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
