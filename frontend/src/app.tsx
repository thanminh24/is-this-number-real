import { CasesPage } from "./desk/cases-page";
import { ReviewPage } from "./desk/review-page";
import { useLiveRun } from "./desk/use-live-run";
import { useRoute } from "./route";
import { ScoresPage } from "./scores-page";

const LINKS = [
  { page: "cases", name: "Cases" },
  { page: "scores", name: "Scores" },
  { page: "review", name: "Review" },
];

export function App() {
  const route = useRoute();
  const live = useLiveRun();
  const page = ["scores", "review"].includes(route.page) ? route.page : "cases";
  return (
    <>
      <header className="top-bar">
        <strong>Investigation desk</strong>
        <nav aria-label="Pages">
          {LINKS.map((link) => (
            <a key={link.page} href={`#${link.page}`} aria-current={link.page === page ? "page" : undefined}>{link.name}</a>
          ))}
        </nav>
      </header>
      {page === "scores" && <ScoresPage />}
      {page === "review" && <ReviewPage name={route.name} />}
      {page === "cases" && <CasesPage isAsking={route.page === "ask"} name={route.name} live={live} />}
    </>
  );
}
