import type { ReactNode } from "react";
import { TableBox } from "../answer/table-box";
import { full, periodName } from "../words";
import { ChartFrame } from "./chart-frame";
import type { GridChart } from "./find-grid";
import { dropCents } from "./rank-bars";

export function GridTable({ chart, menu }: { chart: GridChart; menu: ReactNode }) {
  const write = (value: number | null) => (value === null ? "" : full(dropCents(value)));
  const lines = chart.columns.map((column, place) => [periodName(column, chart.period), ...chart.rows.map((row) => write(row.values[place]))]);
  return (
    <ChartFrame title={chart.name} menu={menu}>
      <TableBox columns={["", ...chart.rows.map((row) => row.label)]} rows={lines} />
    </ChartFrame>
  );
}
