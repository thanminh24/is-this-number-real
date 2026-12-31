/** Round steps that cover every value, at most five or so. */
export function findTicks(lowest: number, highest: number): number[] {
  const range = highest - lowest || 1;
  const power = 10 ** Math.floor(Math.log10(range / 3));
  const step = [1, 2, 5, 10].map((size) => size * power).find((size) => range / size <= 4)!;
  const first = Math.floor(lowest / step);
  const last = Math.max(first + 1, Math.ceil(highest / step));
  return Array.from({ length: last - first + 1 }, (_, place) => (first + place) * step);
}
