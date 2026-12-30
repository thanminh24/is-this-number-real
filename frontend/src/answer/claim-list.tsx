import { useState } from "react";
import type { Claim, Evidence } from "../api";
import { withoutNumbers } from "./plain-text";
import { Proof } from "./proof";

type Props = {
  claims: Claim[];
  evidence: Evidence[];
  asked: string | null;
  onShowStep: (number: string) => void;
};

export function ClaimList({ claims, evidence, asked, onShowStep }: Props) {
  const [open, setOpen] = useState<number | null>(null);
  return (
    <ol className="claims">
      {claims.map((claim, place) => {
        const results = evidence.filter((item) => claim.evidence.includes(item.number));
        const isOpen = open === place;
        return (
          <li key={place}>
            <button type="button" className="claim" aria-expanded={isOpen} onClick={() => setOpen(isOpen ? null : place)}>
              <span>{withoutNumbers(claim.text)}</span>
              <span className="claim-toggle">{isOpen ? "Hide" : "Show"}</span>
            </button>
            {isOpen && <Proof results={results} asked={asked} onShowStep={onShowStep} />}
          </li>
        );
      })}
    </ol>
  );
}
