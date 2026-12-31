const SAMPLES = 100;
const POINTS = 48;
/** Silverman's rule for how much to smooth a sample. */
const SMOOTHING = 0.9;
const NORMAL_QUARTERS = 1.34;

export type Shape = { value: number; width: number }[];

/** Read the edge below which this share of the values lies. */
export function edgeAt(edges: number[], share: number): number {
  const place = share * (edges.length - 1);
  const before = Math.floor(place);
  const after = Math.min(before + 1, edges.length - 1);
  return edges[before] + (edges[after] - edges[before]) * (place - before);
}

/** How common each value is, as a smooth width between 0 and 1. */
export function findShape(edges: number[]): Shape {
  const samples = Array.from({ length: SAMPLES }, (_, place) => edgeAt(edges, (place + 0.5) / SAMPLES));
  const mean = samples.reduce((sum, value) => sum + value, 0) / SAMPLES;
  const deviation = Math.sqrt(samples.reduce((sum, value) => sum + (value - mean) ** 2, 0) / SAMPLES);
  const quarters = (edgeAt(edges, 0.75) - edgeAt(edges, 0.25)) / NORMAL_QUARTERS;
  const [lowest, highest] = [edges[0], edges[edges.length - 1]];
  const reach = SMOOTHING * Math.min(deviation, quarters || deviation) * SAMPLES ** -0.2 || 1;
  const heights = Array.from({ length: POINTS + 1 }, (_, place) => {
    const value = lowest + ((highest - lowest) * place) / POINTS;
    return { value, width: samples.reduce((sum, sample) => sum + Math.exp(-0.5 * ((value - sample) / reach) ** 2), 0) };
  });
  const widest = Math.max(...heights.map((point) => point.width));
  return heights.map((point) => ({ ...point, width: point.width / widest }));
}
