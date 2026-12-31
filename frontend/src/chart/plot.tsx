import type { ReactNode } from "react";
import { compact } from "../words";

/** The size of a wide graph. The browser scales it to the page. */
export const WIDTH = 720;
const HEIGHT = 250;
const EDGE = { top: 22, right: 4, bottom: 24, left: 56 };
const MOST_LABELS = 6;
/** With so few columns, every one keeps its name, also on a narrow screen. */
const FEW_COLUMNS = 7;

/** Where things go. The first column has place 0. */
export type Places = { x: (column: number) => number; y: (value: number) => number; slot: number };

type Props = {
  label: string;
  ticks: number[];
  names: string[];
  onLeave: () => void;
  onPoint?: (column: number) => void;
  children: (places: Places) => ReactNode;
};

/** Name only some columns, so that the names do not touch. */
export const labelEvery = (count: number) => (count <= FEW_COLUMNS ? 1 : Math.ceil(count / MOST_LABELS));

/** Every second name is left out on a narrow screen. */
export const isExtraLabel = (place: number, count: number) =>
  (count > FEW_COLUMNS && (place / labelEvery(count)) % 2 === 1) || undefined;

/** The value axis, the names of the columns, and a wide area to point at each. */
export function ColumnPlot({ label, ticks, names, onLeave, onPoint, children }: Props) {
  const slot = (WIDTH - EDGE.left - EDGE.right) / names.length;
  const [low, high] = [ticks[0], ticks[ticks.length - 1]];
  const height = HEIGHT - EDGE.top - EDGE.bottom;
  const x = (column: number) => EDGE.left + slot * (column + 0.5);
  const y = (value: number) => EDGE.top + ((high - value) / (high - low)) * height;
  return (
    <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={label} onMouseLeave={onLeave}>
      <ValueAxis ticks={ticks} place={y} />
      {children({ x, y, slot })}
      {names.map((name, place) => (
        <g key={place}>
          {onPoint && <rect className="hit" x={EDGE.left + slot * place} y={EDGE.top} width={slot} height={height} onMouseEnter={() => onPoint(place)} />}
          {place % labelEvery(names.length) === 0 && (
            <text className="when" data-extra={isExtraLabel(place, names.length)} x={x(place)} y={HEIGHT - 6} textAnchor="middle">{name}</text>
          )}
        </g>
      ))}
    </svg>
  );
}

export function ValueAxis({ ticks, place }: { ticks: number[]; place: (value: number) => number }) {
  return ticks.map((tick) => (
    <g key={tick}>
      <line className={tick === 0 ? "axis" : "grid"} x1={EDGE.left} x2={WIDTH - EDGE.right} y1={place(tick)} y2={place(tick)} />
      <text x={EDGE.left - 8} y={place(tick) + 4} textAnchor="end">{compact(tick)}</text>
    </g>
  ));
}
