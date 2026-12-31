import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./app";
import "./styles/base.css";
import "./styles/chat.css";
import "./styles/graph.css";
import "./styles/marking.css";
import "./styles/steps.css";
import "./styles/answer.css";
import "./styles/chart.css";
import "./styles/overview.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
