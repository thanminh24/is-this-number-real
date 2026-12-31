import type { ReactNode } from "react";
import { full } from "../words";
import { ChartFrame } from "./chart-frame";
import type { RankChart } from "./find-chart";

const LARGE = 1000;
export const dropCents = (value: number) => (Math.abs(value) >= LARGE ? Math.round(value) : value);

export function RankBars({ chart, menu }: { chart: RankChart; menu?: ReactNode }) {
  const largest = Math.max(...chart.rows.map((row) => Math.abs(row.value))) || 1;
  return (
    <ChartFrame title={chart.name} menu={menu}>
      <ul className="rank">
        {chart.rows.map((row, place) => (
          <li key={place}>
            <span className="rank-label" title={row.label}>{row.label}</span>
            <span className="rank-track"><span style={{ width: `${(Math.abs(row.value) / largest) * 100}%` }} /></span>
            <span className="numbers">{full(dropCents(row.value))}</span>
          </li>
        ))}
      </ul>
    </ChartFrame>
  );
}
