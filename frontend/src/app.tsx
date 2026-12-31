import { useCallback, useEffect, useState } from "react";
import { load, type Upload } from "./api";
import { ChatPage } from "./chat/chat-page";
import { NewChat } from "./chat/new-chat";
import { ReviewPage } from "./chat/review-page";
import { SavedChat } from "./chat/saved-chat";
import { MarkingPage } from "./marking-page";
import { OverviewPage } from "./overview/overview-page";
import { PageSwitch } from "./page-switch";
import { useRoute } from "./route";
import { ScoresPage } from "./scores-page";
import { Sidebar } from "./sidebar/sidebar";
import { useShowsTests } from "./use-runs";

export function App() {
  const route = useRoute();
  const [version, setVersion] = useState(0);
  const [uploads, setUploads] = useState<Upload[]>([]);
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const showsTests = useShowsTests();
  const refresh = useCallback(() => setVersion((earlier) => earlier + 1), []);
  useEffect(() => {
    load<Upload[]>("/api/uploads").then(setUploads).catch(() => setUploads([]));
  }, []);
  useEffect(() => setIsMenuOpen(false), [route]);

  function openPage() {
    if (showsTests && route.page === "scores") return <ScoresPage />;
    if (showsTests && route.page === "review") return <ReviewPage name={route.name} />;
    if (showsTests && route.page === "claims") return <MarkingPage />;
    if (route.page === "overview") return <OverviewPage key={route.name} uploads={uploads} uploadId={route.name} onStart={refresh} />;
    if (route.page === "example") return <SavedChat key={route.name} group="examples" name={route.name} playsAtOnce />;
    if (route.page === "chat") return <ChatPage key={route.name} thread={route.name} version={version} onChange={refresh} />;
    return <NewChat uploads={uploads} onUploads={setUploads} onStart={refresh} />;
  }

  return (
    <div className="app" data-menu={isMenuOpen || undefined}>
      <Sidebar route={route} version={version} showsTests={showsTests} onChange={refresh} />
      <header className="top-bar">
        <button type="button" className="menu-button" aria-expanded={isMenuOpen} onClick={() => setIsMenuOpen(!isMenuOpen)}>
          {isMenuOpen ? "Close" : "Menu"}
        </button>
        <PageSwitch route={route} />
      </header>
      <main className="page">{openPage()}</main>
    </div>
  );
}
