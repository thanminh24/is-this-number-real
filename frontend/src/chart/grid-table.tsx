import type { ReactNode } from "react";
import { full, periodName } from "../words";
import { ChartFrame } from "./chart-frame";
import type { GridChart } from "./find-grid";
import { dropCents } from "./rank-bars";

export function GridTable({ chart, menu }: { chart: GridChart; menu: ReactNode }) {
  return (
    <ChartFrame title={chart.name} menu={menu}>
      <div className="table-box" tabIndex={0}>
        <table>
          <thead><tr><th />{chart.rows.map((row) => <th key={row.label}>{row.label}</th>)}</tr></thead>
          <tbody>
            {chart.columns.map((column, place) => (
              <tr key={column}>
                <td>{periodName(column, chart.period)}</td>
                {chart.rows.map((row) => <td key={row.label}>{row.values[place] === null ? "" : full(dropCents(row.values[place]!))}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </ChartFrame>
  );
}
