export { figures, normalizeOptions, project, projectBoxes, boxesFor, customScene } from './index.mjs';
import type { Box, Face, FigureName } from './index.mjs';
export function validateBoxes(input: Box[]): Box[];
export function scene(name: FigureName, pointer?: [number, number] | null, intensity?: number): Face[];
export function prepareCustomScene(boxes: Box[]): (pointer?: [number, number] | null, intensity?: number) => Face[];
