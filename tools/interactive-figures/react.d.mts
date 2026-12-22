import type { HTMLAttributes, ReactElement } from 'react';
import type { FigureOptions } from './index.mjs';
export function Figure(props: FigureOptions & Omit<HTMLAttributes<HTMLDivElement>, 'label'>): ReactElement;
export function Terrain(props: FigureOptions & Omit<HTMLAttributes<HTMLDivElement>, 'label'>): ReactElement;
export function Stack(props: FigureOptions & Omit<HTMLAttributes<HTMLDivElement>, 'label'>): ReactElement;
export function Signal(props: FigureOptions & Omit<HTMLAttributes<HTMLDivElement>, 'label'>): ReactElement;
