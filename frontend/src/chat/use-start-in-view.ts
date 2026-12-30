import { useEffect, type RefObject } from "react";

const SETTLE_MS = 1000;

/** Stay at this turn while the earlier ones above it still load. */
export function useStartInView(box: RefObject<HTMLElement>, isWanted: boolean) {
  useEffect(() => {
    const list = box.current?.parentElement;
    if (!isWanted || !list) return;
    const observer = new ResizeObserver(() => box.current?.scrollIntoView({ block: "start" }));
    observer.observe(list);
    const timer = window.setTimeout(() => observer.disconnect(), SETTLE_MS);
    return () => {
      window.clearTimeout(timer);
      observer.disconnect();
    };
  }, [box, isWanted]);
}
