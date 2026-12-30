import type { ReactNode } from "react";

export type Area = "list" | "work" | "answer";

const AREAS: { area: Area; name: string }[] = [
  { area: "list", name: "Cases" },
  { area: "work", name: "Agents" },
  { area: "answer", name: "Answer" },
];

type Props = { area: Area; onArea: (area: Area) => void; list: ReactNode; children: ReactNode };

export function Desk({ area, onArea, list, children }: Props) {
  return (
    <main className="desk" data-area={area}>
      <nav className="area-tabs" aria-label="Areas">
        {AREAS.map((item) => (
          <button type="button" key={item.area} aria-pressed={item.area === area} onClick={() => onArea(item.area)}>
            {item.name}
          </button>
        ))}
      </nav>
      <section className="list-area" aria-label="Cases">{list}</section>
      {children}
    </main>
  );
}

export function EmptyDesk({ children }: { children: ReactNode }) {
  return (
    <>
      <section className="work-area" aria-label="Agents at work"><div className="blank">{children}</div></section>
      <section className="answer-area" aria-label="Answer"><p className="blank muted">No answer yet.</p></section>
    </>
  );
}
