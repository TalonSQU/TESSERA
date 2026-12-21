import type { HTMLAttributes, ReactElement } from 'react';
import type { FigureOptions } from './index.mjs';
export function Figure(props: FigureOptions & Omit<HTMLAttributes<HTMLDivElement>, 'label'>): ReactElement;
