import type { ReactNode } from "react";

type Props = { title: string; menu?: ReactNode; shown?: string | null; isPlain?: boolean; children: ReactNode };

/** The title, the choice of graph type, and the value that is pointed at. */
export function ChartFrame({ title, menu, shown, isPlain, children }: Props) {
  return (
    <figure className="chart" data-plain={isPlain || undefined}>
      <figcaption>
        <strong>{title}</strong>
        {menu}
        {shown !== undefined && <span className="numbers shown">{shown ?? "Point at the graph to see a value"}</span>}
      </figcaption>
      {children}
    </figure>
  );
}
