import { compact } from "../words";
import { EDGE, WIDTH } from "./plot";

export function ValueAxis({ ticks, place }: { ticks: number[]; place: (value: number) => number }) {
  return ticks.map((tick) => (
    <g key={tick}>
      <line className={tick === 0 ? "axis" : "grid"} x1={EDGE.left} x2={WIDTH - EDGE.right} y1={place(tick)} y2={place(tick)} />
      <text x={EDGE.left - 8} y={place(tick) + 4} textAnchor="end">{compact(tick)}</text>
    </g>
  ));
}
