'use client';
import { createElement, useEffect, useRef } from 'react';
import { mount } from './index.mjs';

// React owns the host. The renderer owns only the SVG inside it.
export function Figure({ figure = 'terrain', intensity = 0.5, play = false, boxes = null,
  label = 'Interactive isometric figure', ...hostProps }) {
  const host = useRef(null);
  const instance = useRef(null);
  useEffect(() => {
    const fig = mount(host.current, { figure, intensity, play, label, boxes });
    instance.current = fig;
    return () => { fig.destroy(); instance.current = null; };
  }, []);
  useEffect(() => {
    instance.current?.update({ figure, intensity, play, label, boxes });
  }, [figure, intensity, play, label, boxes]);
  return createElement('div', { ...hostProps, ref: host, style: {
    aspectRatio: '5 / 4', ...hostProps.style,
  } });
}
