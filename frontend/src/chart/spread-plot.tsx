import { useState, type ReactNode } from "react";
import { compact } from "../words";
import { ChartFrame } from "./chart-frame";
import type { SpreadChart } from "./find-grid";
import { EDGE, HEIGHT, PLOT_WIDTH, scaleUp, WIDTH } from "./plot";
import { edgeAt, findShape } from "./spread";
import { findTicks } from "./ticks";
import { ValueAxis } from "./value-axis";

const WIDEST_HALF = 40;
const BOX_HALF = 22;
const THIN_HALF = 3;
const LONGEST_LABEL = 9;

type Props = { chart: SpreadChart; isViolin: boolean; menu: ReactNode };

/** How the values of each group spread, with the middle value marked. */
export function SpreadPlot({ chart, isViolin, menu }: Props) {
  const [pointed, setPointed] = useState<number | null>(null);
  const edges = chart.groups.flatMap((group) => group.edges);
  const ticks = findTicks(Math.min(0, ...edges), Math.max(...edges));
  const y = scaleUp(ticks);
  const slot = PLOT_WIDTH / chart.groups.length;
  const shown = pointed === null ? null : chart.groups[pointed];
  return (
    <ChartFrame title={chart.name} menu={menu} shown={shown && describe(shown)}>
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={`${chart.name}, ${chart.groups.length} groups`} onMouseLeave={() => setPointed(null)}>
        <ValueAxis ticks={ticks} place={y} />
        {chart.groups.map((group, place) => {
          const x = EDGE.left + slot * (place + 0.5);
          const half = Math.min(WIDEST_HALF, slot / 2 - 2);
          return (
            <g key={group.label} className="spread" onMouseEnter={() => setPointed(place)} data-pointed={pointed === place || undefined}>
              <rect className="hit" x={x - slot / 2} y={EDGE.top} width={slot} height={HEIGHT - EDGE.top - EDGE.bottom} />
              {isViolin && <path className="violin" d={violinPath(group.edges, x, half, y)} />}
              <Quarters edges={group.edges} x={x} half={isViolin ? THIN_HALF : Math.min(BOX_HALF, half)} y={y} />
              <text className="when" x={x} y={HEIGHT - 6} textAnchor="middle">{shortLabel(group.label, chart.groups.length)}</text>
            </g>
          );
        })}
      </svg>
      <p className="muted">
        {isViolin ? "Wider means more days near that value. " : "The thin line runs from the lowest to the highest day. "}
        The box holds the middle half of the days, and its mark is the middle day.
      </p>
    </ChartFrame>
  );
}

type QuarterProps = { edges: number[]; x: number; half: number; y: (value: number) => number };

function Quarters({ edges, x, half, y }: QuarterProps) {
  const [low, middle, high] = [0.25, 0.5, 0.75].map((part) => y(edgeAt(edges, part)));
  return (
    <>
      <line className="whisker" x1={x} x2={x} y1={y(edges[0])} y2={y(edges[edges.length - 1])} />
      <rect className="box" x={x - half} y={high} width={half * 2} height={Math.max(low - high, 1)} />
      <line className="middle" x1={x - half - 2} x2={x + half + 2} y1={middle} y2={middle} />
    </>
  );
}

function violinPath(edges: number[], x: number, half: number, y: (value: number) => number): string {
  const shape = findShape(edges);
  const right = shape.map((point) => `${x + point.width * half} ${y(point.value)}`);
  const left = [...shape].reverse().map((point) => `${x - point.width * half} ${y(point.value)}`);
  return `M${[...right, ...left].join("L")}Z`;
}

function describe({ label, edges }: SpreadChart["groups"][number]): string {
  const [low, middle, high] = [0.25, 0.5, 0.75].map((part) => compact(edgeAt(edges, part)));
  return `${label}: middle ${middle}, middle half ${low} to ${high}, lowest ${compact(edges[0])}, highest ${compact(edges[edges.length - 1])}`;
}

const shortLabel = (label: string, count: number) => (count > 5 || label.length > LONGEST_LABEL ? label.slice(0, 3) : label);
