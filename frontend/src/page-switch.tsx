import { useEffect, useRef } from "react";
import type { Route } from "./route";

const CHAT_PAGES = ["", "new", "chat", "example"];

/** Go between the chat and the data, and come back to the chat that was open. */
export function PageSwitch({ route }: { route: Route }) {
  const isChat = CHAT_PAGES.includes(route.page);
  const isData = route.page === "overview";
  const last = useRef({ chat: "new", data: "overview" });
  useEffect(() => {
    const address = route.name ? `${route.page}/${route.name}` : route.page;
    if (isChat) last.current.chat = address || "new";
    if (isData) last.current.data = address;
  }, [route, isChat, isData]);
  const go = (page: "chat" | "data") => {
    window.location.hash = last.current[page];
  };
  return (
    <nav className="page-switch" aria-label="Chat or data">
      <button type="button" aria-current={isChat ? "page" : undefined} onClick={() => go("chat")}>Chat</button>
      <button type="button" aria-current={isData ? "page" : undefined} onClick={() => go("data")}>Data</button>
    </nav>
  );
}
