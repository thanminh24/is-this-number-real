import type { ReactNode } from "react";

const EVIDENCE = /\s*[([]\s*E\d+(?:(?:\s*[-–,;]\s*|\s+(?:and|to)\s+)E?\d+)*\s*[)\]]/g;
const BULLET = /^\s*[-*•]\s+/;

/** Evidence numbers are for the program. People open the proof instead. */
export const withoutNumbers = (text: string) => text.replace(EVIDENCE, "");

function withBold(line: string): ReactNode[] {
  return line.split(/\*\*(.+?)\*\*/g).map((part, place) => (place % 2 ? <strong key={place}>{part}</strong> : part));
}

export function PlainText({ text }: { text: string }) {
  const lines = withoutNumbers(text).split("\n").filter((line) => line.trim());
  const blocks: string[][] = [];
  for (const line of lines) {
    const last = blocks[blocks.length - 1];
    if (BULLET.test(line) && last && BULLET.test(last[0])) last.push(line);
    else blocks.push([line]);
  }
  return (
    <div className="plain-text">
      {blocks.map((block, place) =>
        BULLET.test(block[0]) ? (
          <ul key={place}>{block.map((line, row) => <li key={row}>{withBold(line.replace(BULLET, ""))}</li>)}</ul>
        ) : (
          <p key={place}>{withBold(block[0])}</p>
        ),
      )}
    </div>
  );
}
