import { useState, type ReactNode } from "react";
import { compact } from "../words";
import { ChartFrame } from "./chart-frame";
import type { SpreadChart } from "./find-grid";
import { ColumnPlot } from "./plot";
import { edgeAt, findShape } from "./spread";
import { findTicks } from "./ticks";

const WIDEST_HALF = 40;
const BOX_HALF = 22;
const THIN_HALF = 3;
const QUARTERS = [0.25, 0.5, 0.75];
const LONGEST_LABEL = 9;

type Props = { chart: SpreadChart; isViolin: boolean; menu: ReactNode };

/** How the values of each group spread, with the middle value marked. */
export function SpreadPlot({ chart, isViolin, menu }: Props) {
  const [pointed, setPointed] = useState<number | null>(null);
  const edges = chart.groups.flatMap((group) => group.edges);
  const ticks = findTicks(Math.min(0, ...edges), Math.max(...edges));
  const names = chart.groups.map((group) => shortLabel(group.label, chart.groups.length));
  const shown = pointed === null ? null : chart.groups[pointed];
  return (
    <ChartFrame title={chart.name} menu={menu} shown={shown && describe(shown)}>
      <ColumnPlot label={`${chart.name}, ${chart.groups.length} groups`} ticks={ticks} names={names} onLeave={() => setPointed(null)} onPoint={setPointed}>
        {({ x, y, slot }) => chart.groups.map((group, place) => {
          const half = Math.min(WIDEST_HALF, slot / 2 - 2);
          return (
            <g key={group.label} className="spread" data-pointed={pointed === place || undefined}>
              {isViolin && <path className="violin" d={violinPath(group.edges, x(place), half, y)} />}
              <Quarters edges={group.edges} x={x(place)} half={isViolin ? THIN_HALF : Math.min(BOX_HALF, half)} y={y} />
            </g>
          );
        })}
      </ColumnPlot>
      <p className="muted">
        {isViolin ? "Wider means more days near that value. " : "The thin line runs from the lowest to the highest day. "}
        The box holds the middle half of the days, and its mark is the middle day.
      </p>
    </ChartFrame>
  );
}

type QuarterProps = { edges: number[]; x: number; half: number; y: (value: number) => number };

function Quarters({ edges, x, half, y }: QuarterProps) {
  const [low, middle, high] = QUARTERS.map((part) => y(edgeAt(edges, part)));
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
  const [low, middle, high] = QUARTERS.map((part) => compact(edgeAt(edges, part)));
  return `${label}: middle ${middle}, middle half ${low} to ${high}, lowest ${compact(edges[0])}, highest ${compact(edges[edges.length - 1])}`;
}

const shortLabel = (label: string, count: number) => (count > 5 || label.length > LONGEST_LABEL ? label.slice(0, 3) : label);
