export type FigureName = 'terrain' | 'stack' | 'signal';
export interface Box { x: number; y: number; z: number; w: number; d: number; h: number }
export interface FigureOptions {
  figure?: FigureName;
  intensity?: number;
  play?: boolean;
  theme?: 'auto' | 'light' | 'dark';
  onRead?: ((text: string) => void) | null;
  label?: string;
  boxes?: Box[] | null;
}
export interface FigureHandle { update(options?: FigureOptions): void; destroy(): void }
export interface Face { side: 'top' | 'left' | 'right'; points: [number, number][] }
export const figures: readonly FigureName[];
export function normalizeOptions(options?: FigureOptions): Required<FigureOptions>;
export function mount(host: Element, options?: FigureOptions): FigureHandle;
export function toSvg(options?: FigureOptions): string;
export function project(x: number, y: number, z: number): [number, number];
export function boxesFor(name: FigureName, pointer?: [number, number] | null, intensity?: number): Box[];
export function projectBoxes(boxes: Box[]): Face[];
export function customScene(boxes: Box[], pointer?: [number, number] | null, intensity?: number): Face[];
export function terrain(host: Element, options?: FigureOptions): FigureHandle;
export function stack(host: Element, options?: FigureOptions): FigureHandle;
export function signal(host: Element, options?: FigureOptions): FigureHandle;
