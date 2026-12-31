import { useState, type ReactNode } from "react";
import { Donut } from "./donut";
import { GridLines } from "./grid-lines";
import { GridTable } from "./grid-table";
import { Heatmap } from "./heatmap";
import { RankBars } from "./rank-bars";
import { ScatterPlot } from "./scatter-plot";
import { SpreadPlot } from "./spread-plot";
import { StackedBars } from "./stacked-bars";
import { TimeBars } from "./time-bars";
import { VIEW_NAMES, type View, type ViewKind } from "./views";

/** Draw the first view, and offer the others that fit the same data. */
export function Graph({ views }: { views: View[] }) {
  const [kind, setKind] = useState<ViewKind | null>(null);
  const view = views.find((item) => item.kind === kind) ?? views[0];
  if (!view) return null;
  const menu = views.length > 1 && (
    <select className="graph-kind" aria-label="Type of graph" value={view.kind} onChange={(event) => setKind(event.target.value as ViewKind)}>
      {views.map((item) => <option key={item.kind} value={item.kind}>{VIEW_NAMES[item.kind]}</option>)}
    </select>
  );
  return draw(view, menu);
}

function draw(view: View, menu: ReactNode) {
  switch (view.kind) {
    case "bars":
    case "line":
      return <TimeBars chart={view.chart} asked={view.asked} odd={view.odd} isLine={view.kind === "line"} menu={menu} />;
    case "ranking":
      return <RankBars chart={view.chart} menu={menu} />;
    case "donut":
      return <Donut chart={view.chart} menu={menu} />;
    case "stacked":
      return <StackedBars chart={view.chart} menu={menu} />;
    case "lines":
      return <GridLines chart={view.chart} menu={menu} />;
    case "heatmap":
      return <Heatmap chart={view.chart} menu={menu} />;
    case "table":
      return <GridTable chart={view.chart} menu={menu} />;
    case "violin":
    case "box":
      return <SpreadPlot chart={view.chart} isViolin={view.kind === "violin"} menu={menu} />;
    case "scatter":
      return <ScatterPlot chart={view.chart} menu={menu} />;
  }
}
