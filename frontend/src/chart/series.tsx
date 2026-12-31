import type { GridChart, GridRow } from "./find-grid";
import { OTHERS } from "./find-chart";

const MOST_COLOURS = 5;

/** A fixed colour for each place, and grey for everything outside the named parts. */
export const seriesColour = (label: string, place: number) =>
  label === OTHERS ? "var(--series-others)" : `var(--series-${place + 1})`;

export const hasColours = (rows: GridRow[]) => rows.filter((row) => row.label !== OTHERS).length <= MOST_COLOURS;

/** Join the parts after the largest five, so that every part keeps a colour. */
export function joinSmallRows(chart: GridChart): GridChart {
  if (hasColours(chart.rows)) return chart;
  const sum = (row: GridRow) => row.values.reduce<number>((total, value) => total + (value ?? 0), 0);
  const named = chart.rows.filter((row) => row.label !== OTHERS).sort((first, second) => sum(second) - sum(first));
  const kept = named.slice(0, MOST_COLOURS);
  const rest = chart.rows.filter((row) => !kept.includes(row));
  const values = chart.columns.map((_, place) => rest.reduce((total, row) => total + (row.values[place] ?? 0), 0));
  return { ...chart, rows: [...kept, { label: OTHERS, values }] };
}

export function Legend({ rows }: { rows: GridRow[] }) {
  return (
    <ul className="legend">
      {rows.map((row, place) => (
        <li key={row.label}><span className="swatch" style={{ background: seriesColour(row.label, place) }} />{row.label}</li>
      ))}
    </ul>
  );
}
