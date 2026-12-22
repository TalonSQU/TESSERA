'use client';
import { createElement, useEffect, useRef } from 'react';
import { mount } from './index.mjs';

// React owns the host. The renderer owns only the SVG inside it.
export function Figure({ figure = 'terrain', intensity = 0.5, play = false, boxes = null,
  label = 'Interactive isometric figure', theme = 'auto', onRead = null, ...hostProps }) {
  const host = useRef(null);
  const instance = useRef(null);
  useEffect(() => {
    const fig = mount(host.current, { figure, intensity, play, label, boxes, theme, onRead });
    instance.current = fig;
    return () => { fig.destroy(); instance.current = null; };
  }, []);
  useEffect(() => {
    instance.current?.update({ figure, intensity, play, label, boxes, theme, onRead });
  }, [figure, intensity, play, label, boxes, theme, onRead]);
  return createElement('div', { ...hostProps, ref: host, style: {
    aspectRatio: '5 / 4', ...hostProps.style,
  } });
}

export function Terrain(props) { return createElement(Figure, { ...props, figure: 'terrain', boxes: null }); }

export function Stack(props) { return createElement(Figure, { ...props, figure: 'stack', boxes: null }); }

export function Signal(props) { return createElement(Figure, { ...props, figure: 'signal', boxes: null }); }
