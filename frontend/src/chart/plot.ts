/** The size of a wide graph. The browser scales it to the page. */
export const WIDTH = 720;
export const HEIGHT = 260;
export const EDGE = { top: 12, right: 4, bottom: 24, left: 56 };
export const PLOT_WIDTH = WIDTH - EDGE.left - EDGE.right;
const MOST_LABELS = 6;

/** Place a value between the first and the last tick. */
export function scaleUp(ticks: number[]) {
  const [low, high] = [ticks[0], ticks[ticks.length - 1]];
  return (value: number) => EDGE.top + ((high - value) / (high - low)) * (HEIGHT - EDGE.top - EDGE.bottom);
}

/** Label only some columns, so that the names do not touch. */
export const labelEvery = (count: number) => Math.ceil(count / MOST_LABELS);

/** Every second label is left out on a narrow screen. */
export const isExtraLabel = (place: number, count: number) => (place / labelEvery(count)) % 2 === 1 || undefined;
