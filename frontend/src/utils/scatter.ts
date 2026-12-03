export interface PlotPoint { id: string; name: string; x: number; y: number; empty: boolean; detail: string }
export type Domain = readonly [number, number];

export function upperBound(value: number): number {
  if (value <= 0) return 1;
  const magnitude = 10 ** Math.floor(Math.log10(value));
  return Math.ceil(value / magnitude * 2) / 2 * magnitude;
}
export function temperatureDomain(values: number[]): Domain {
  if (!values.length) return [0, 5];
  const low = Math.floor(Math.min(...values) / 5) * 5;
  const high = Math.ceil(Math.max(...values) / 5) * 5;
  return low === high ? [low - 5, high + 5] : [low, high];
}
export function project(value: number, domain: Domain, start: number, end: number): number {
  return start + (value - domain[0]) / (domain[1] - domain[0]) * (end - start);
}
export function ticks(domain: Domain): number[] {
  return Array.from({ length: 5 }, (_, i) => domain[0] + (domain[1] - domain[0]) * i / 4);
}
