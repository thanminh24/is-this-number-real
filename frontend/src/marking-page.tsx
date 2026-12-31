import { useEffect, useState } from "react";
import { ResultText } from "./answer/result-text";
import { describeError, load, type Evidence } from "./api";
import { describeMeasurement, describeQuery, isMeasurement, isQuery, requestText, toolName } from "./words";

type Mark = "yes" | "no" | "unsure";
type Claim = { name: string; question: string; text: string; proof: Evidence[] };
type Sheet = { claims: Claim[]; marks: Record<string, Mark> };

const CHOICES: { mark: Mark; label: string }[] = [
  { mark: "yes", label: "Supported" },
  { mark: "no", label: "Not supported" },
  { mark: "unsure", label: "Cannot tell" },
];

const CUT = /^\((only the first |cut here)/m;

export function MarkingPage() {
  const [sheet, setSheet] = useState<Sheet | null>(null);
  const [place, setPlace] = useState(0);
  const [problem, setProblem] = useState<string | null>(null);
  useEffect(() => {
    load<Sheet>("/api/claims")
      .then((loaded) => {
        setSheet(loaded);
        setPlace(findOpen(loaded.claims, loaded.marks, 0));
      })
      .catch((error) => setProblem(describeError(error)));
  }, []);
  const claims = sheet?.claims ?? [];
  const marks = sheet?.marks ?? {};
  const claim = claims[place];

  function save(mark: Mark) {
    load<Sheet["marks"]>("/api/claims", { name: claim.name, supported: mark })
      .then((saved) => {
        setProblem(null);
        setSheet({ claims, marks: saved });
        setPlace(marks[claim.name] ? place + 1 : findOpen(claims, saved, place + 1));
      })
      .catch((error) => setProblem(describeError(error)));
  }

  return (
    <div className="plain-page">
      <h1>Mark the claims</h1>
      {problem && <p role="alert" className="problem">{problem}</p>}
      {!sheet && !problem && <p className="muted">Loading</p>}
      {sheet && claims.length === 0 && <p className="muted">No claims are chosen yet.</p>}
      {claims.length > 0 && (
        <nav className="mark-steps" aria-label="Claims">
          <span className="muted numbers">{claims.filter((item) => marks[item.name]).length} of {claims.length} marked</span>
          <button type="button" disabled={place === 0} onClick={() => setPlace(place - 1)}>Previous</button>
          <button type="button" disabled={!claim} onClick={() => setPlace(place + 1)}>Next</button>
        </nav>
      )}
      {claims.length > 0 && !claim && <p>That was the last claim. Thank you. Your marks are saved.</p>}
      {claim && <ClaimToMark key={claim.name} claim={claim} number={place + 1} mark={marks[claim.name]} onMark={save} />}
    </div>
  );
}

/** The first claim without a mark, from this place on. The end when there is none. */
function findOpen(claims: Claim[], marks: Sheet["marks"], from: number): number {
  const found = claims.findIndex((claim, place) => place >= from && !marks[claim.name]);
  return found === -1 ? claims.length : found;
}

type ClaimProps = { claim: Claim; number: number; mark?: Mark; onMark: (mark: Mark) => void };

function ClaimToMark({ claim, number, mark, onMark }: ClaimProps) {
  return (
    <>
      <section className="mark-claim">
        <p className="muted">Question: {claim.question}</p>
        <h2>Claim {number}</h2>
        <p className="claim-text">{claim.text}</p>
        <div className="mark-choices">
          {CHOICES.map((choice) => (
            <button key={choice.mark} type="button" aria-pressed={mark === choice.mark} onClick={() => onMark(choice.mark)}>
              {choice.label}
            </button>
          ))}
        </div>
        <details open={number === 1}>
          <summary>How to decide</summary>
          <p>Supported: every fact in the claim is in the proof below, or follows by simple arithmetic. A rounded number is fine: 2,350 for 2,349.80.</p>
          <p>Not supported: one number, date, name or direction is different, cannot be found, or goes further than the proof shows. A cause must be shown, not guessed.</p>
        </details>
      </section>
      <section>
        <h2>Proof</h2>
        {claim.proof.map((result) => <Result key={result.number} result={result} />)}
      </section>
    </>
  );
}

function Result({ result }: { result: Evidence }) {
  return (
    <article className="mark-proof">
      <h3>{result.number}: {toolName(result.tool)} {describeRequest(result)}</h3>
      <ResultText text={result.result} />
      {CUT.test(result.result) && <p className="muted">This result was cut short. The agent saw no more than this.</p>}
      {isQuery(result.tool) && (
        <details>
          <summary>Show the query</summary>
          <pre>{requestText(result.request)}</pre>
        </details>
      )}
    </article>
  );
}

function describeRequest({ tool, request }: Evidence): string {
  if (isQuery(tool)) return describeQuery(requestText(request));
  return isMeasurement(tool) ? describeMeasurement(request) : requestText(request);
}
