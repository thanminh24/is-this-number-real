import { requestText } from "../words";

/** The query is for people who want to check it, so it opens on a click. */
export function QueryText({ request }: { request?: Record<string, unknown> | null }) {
  return (
    <details className="query">
      <summary>Show query</summary>
      <pre>{requestText(request)}</pre>
    </details>
  );
}
