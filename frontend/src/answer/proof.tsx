import { useEffect, useRef } from "react";
import type { Evidence } from "../api";
import { agentName, requestText, toolName } from "../words";
import { ResultText } from "./result-text";

export function Proof({ evidence, onShowStep }: { evidence: Evidence; onShowStep: () => void }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    box.current?.scrollIntoView({ block: "nearest" });
  }, [evidence.number]);
  return (
    <div className="proof" ref={box}>
      <p>
        <strong>{evidence.number}</strong> {toolName(evidence.tool)} by {agentName(evidence.agent).toLowerCase()}
        <button type="button" className="link narrow-only" onClick={onShowStep}>Show step</button>
      </p>
      <ResultText text={evidence.result} />
      <pre className="request">{requestText(evidence.request)}</pre>
    </div>
  );
}
