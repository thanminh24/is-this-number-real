import { useState } from "react";
import type { Claim, Evidence } from "../api";
import { Proof } from "./proof";

type Props = {
  claims: Claim[];
  evidence: Evidence[];
  asked: string | null;
  marked: string | null;
  onMark: (number: string | null) => void;
  onShowStep: () => void;
};

export function ClaimList({ claims, evidence, asked, marked, onMark, onShowStep }: Props) {
  const [open, setOpen] = useState<number | null>(null);
  function show(place: number, number: string) {
    const isShown = open === place && marked === number;
    setOpen(isShown ? null : place);
    onMark(isShown ? null : number);
  }
  return (
    <ol className="claims">
      {claims.map((claim, place) => {
        const isOpen = open === place;
        const proof = isOpen && evidence.find((item) => item.number === marked);
        return (
          <li key={place} className={isOpen ? "open" : undefined}>
            <div className="claim">
              <button
                type="button"
                className="claim-text"
                aria-expanded={isOpen}
                onClick={() => show(place, isOpen && marked ? marked : claim.evidence[0])}
              >
                <span>{claim.text}</span>
              </button>
              <span className="claim-numbers">
                {claim.evidence.map((number) => (
                  <button
                    type="button"
                    key={number}
                    className="evidence-number"
                    aria-label={`Show proof ${number}`}
                    aria-pressed={isOpen && marked === number}
                    onClick={() => show(place, number)}
                  >
                    {number}
                  </button>
                ))}
              </span>
            </div>
            {proof && <Proof evidence={proof} asked={asked} onShowStep={onShowStep} />}
          </li>
        );
      })}
    </ol>
  );
}
