import { useEffect, useState } from "react";
import { AskPage } from "./ask-page";
import { ExamplesPage, ReviewPage } from "./runs-page";
import { ScoresPage } from "./scores-page";

const PAGES = [
  { path: "#examples", name: "Examples", view: ExamplesPage },
  { path: "#ask", name: "Ask", view: AskPage },
  { path: "#scores", name: "Scores", view: ScoresPage },
  { path: "#review", name: "Review", view: ReviewPage },
];

function usePath(): string {
  const [path, setPath] = useState(window.location.hash);
  useEffect(() => {
    const update = () => setPath(window.location.hash);
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);
  return path;
}

export function App() {
  const path = usePath();
  const page = PAGES.find((item) => item.path === path) ?? PAGES[0];
  const View = page.view;
  return (
    <>
      <header className="top-bar">
        <strong>Is this number real?</strong>
        <nav>
          {PAGES.map((item) => (
            <a key={item.path} href={item.path} aria-current={item === page ? "page" : undefined}>{item.name}</a>
          ))}
        </nav>
      </header>
      <main>
        <section className="intro">
          <h1>Why did this number change?</h1>
          <p>Agents look for the cause, and show the query or document behind every claim.</p>
        </section>
        <View />
      </main>
    </>
  );
}
