import { full } from "../words";
import type { RankChart } from "./find-chart";

const LARGE = 1000;
const dropCents = (value: number) => (Math.abs(value) >= LARGE ? Math.round(value) : value);

export function RankBars({ chart }: { chart: RankChart }) {
  const largest = Math.max(...chart.rows.map((row) => Math.abs(row.value))) || 1;
  return (
    <figure className="chart">
      <figcaption><strong>{chart.name}</strong></figcaption>
      <ul className="rank">
        {chart.rows.map((row, place) => (
          <li key={place}>
            <span className="rank-label" title={row.label}>{row.label}</span>
            <span className="rank-track"><span style={{ width: `${(Math.abs(row.value) / largest) * 100}%` }} /></span>
            <span className="numbers">{full(dropCents(row.value))}</span>
          </li>
        ))}
      </ul>
    </figure>
  );
}
