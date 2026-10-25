import * as React from 'react';

/** 16×16 grid, 1.5px stroke, round caps and joins. `fill: true` marks the few solid shapes. */
type Part = { d: string; fill?: boolean } | { c: [number, number, number]; fill?: boolean } | { r: [number, number, number, number, number] };

const P = (d: string): Part => ({ d });
const C = (x: number, y: number, r: number, fill = false): Part => ({ c: [x, y, r], fill });
const R = (x: number, y: number, w: number, h: number, rx: number): Part => ({ r: [x, y, w, h, rx] });

export const ICONS = {
  'voice': [P('M4.5 10a3.5 3.5 0 0 1 7 0'), P('M1.75 10h12.5'), P('M4.75 12.75h6.5')],
  'mic': [R(5.5, 1.75, 5, 8, 2.5), P('M3.25 7.5a4.75 4.75 0 0 0 9.5 0'), P('M8 12.25v2')],
  'mic-off': [P('M10.5 6.5V4.25a2.5 2.5 0 0 0-4.9-.7'), P('M5.5 6.25v1a2.5 2.5 0 0 0 4.1 1.9'), P('M3.25 7.5a4.75 4.75 0 0 0 7.6 3.8'), P('M12.6 8.6c.1-.36.15-.73.15-1.1'), P('M8 12.25v2'), P('M2.25 2.25l11.5 11.5')],
  'stop': [R(4, 4, 8, 8, 1.75)],
  'pause': [P('M5.75 3.75v8.5'), P('M10.25 3.75v8.5')],
  'play': [P('M5 3.5v9l7.25-4.5z')],
  'send': [P('M8 13.25V2.75'), P('M3.75 7L8 2.75 12.25 7')],
  'plus': [P('M8 3v10'), P('M3 8h10')],
  'search': [C(7, 7, 4.25), P('M10.25 10.25l3.25 3.25')],
  'chevron-down': [P('M4 6l4 4 4-4')],
  'chevron-up': [P('M4 10l4-4 4 4')],
  'chevron-right': [P('M6 4l4 4-4 4')],
  'chevron-left': [P('M10 4L6 8l4 4')],
  'check': [P('M3 8.5l3.25 3.25L13 5')],
  'x': [P('M4 4l8 8'), P('M12 4l-8 8')],
  'copy': [R(5.5, 5.5, 8, 8, 1.75), P('M10.5 5.5V4.25c0-.97-.78-1.75-1.75-1.75h-4.5c-.97 0-1.75.78-1.75 1.75v4.5c0 .97.78 1.75 1.75 1.75H5.5')],
  'retry': [P('M13.25 8a5.25 5.25 0 1 1-1.54-3.71'), P('M13.25 2.5v3h-3')],
  'settings': [P('M2.5 4.5h6.25'), P('M12.75 4.5h.75'), P('M2.5 11.5h.75'), P('M7.25 11.5h6.25'), C(10.75, 4.5, 1.75), C(5.25, 11.5, 1.75)],
  'history': [C(8, 8, 5.75), P('M8 5v3.25l2.25 1.5')],
  'explore': [C(8, 8, 5.75), P('M10.5 5.5L9.1 9.1 5.5 10.5 6.9 6.9z')],
  'memory': [P('M8 2.25l5.75 3L8 8.25l-5.75-3z'), P('M2.25 8.25L8 11.25l5.75-3'), P('M2.25 11L8 14l5.75-3')],
  'automation': [P('M9.25 1.75L3.75 9h4.25l-1.25 5.25L12.25 7H8z')],
  'sidebar': [R(2, 2.75, 12, 10.5, 2), P('M6.25 2.75v10.5')],
  'cloud': [P('M4.6 12.75h6.9a3.1 3.1 0 0 0 .3-6.18 4.1 4.1 0 0 0-7.85 1.07 2.6 2.6 0 0 0 .65 5.11z')],
  'device': [R(3, 3.25, 10, 7.25, 1.25), P('M1.5 12.75h13')],
  'external': [P('M6.25 3.5h6.25v6.25'), P('M12.5 3.5L4 12')],
  'alert': [P('M8 2.25L14.25 13H1.75z'), P('M8 6.5v3'), P('M8 11.25v.01')],
  'info': [C(8, 8, 5.75), P('M8 7.25v4'), P('M8 4.85v.01')],
  'check-circle': [C(8, 8, 5.75), P('M5.5 8.25l1.75 1.75L10.5 6.5')],
  'x-circle': [C(8, 8, 5.75), P('M6 6l4 4'), P('M10 6l-4 4')],
  'trash': [P('M2.75 4.25h10.5'), P('M6.25 4.25V2.75h3.5v1.5'), P('M4.25 4.25l.65 9h6.2l.65-9')],
  'edit': [P('M10.25 2.75l3 3-7.5 7.5h-3v-3z'), P('M8.75 4.25l3 3')],
  'more': [C(3.75, 8, 0.9, true), C(8, 8, 0.9, true), C(12.25, 8, 0.9, true)],
  'speaker': [P('M2.5 6h2.25L8.5 3v10L4.75 10H2.5z'), P('M11 5.25a3.75 3.75 0 0 1 0 5.5')],
  'lock': [R(3.25, 7, 9.5, 6.75, 1.75), P('M5.25 7V5a2.75 2.75 0 0 1 5.5 0v2')],
  'activity': [P('M1.5 8h2.75l2-4.75 3.5 9.5 2-4.75h2.75')],
  'companion': [P('M3 3.25h10c.55 0 1 .45 1 1v6.25c0 .55-.45 1-1 1H7.25L4.25 14v-2.5H3c-.55 0-1-.45-1-1V4.25c0-.55.45-1 1-1z')],
  'deep': [C(8, 8, 5.75), C(8, 8, 2.75), C(8, 8, 0.75, true)],
  'tutor': [P('M2 3.5h4.25C7.2 3.5 8 4.3 8 5.25v8.5c0-.97-.78-1.75-1.75-1.75H2z'), P('M14 3.5H9.75C8.8 3.5 8 4.3 8 5.25v8.5c0-.97.78-1.75 1.75-1.75H14z')],
  'brainstorm': [P('M8 1.75v2.5'), P('M8 11.75v2.5'), P('M1.75 8h2.5'), P('M11.75 8h2.5'), P('M3.6 3.6l1.75 1.75'), P('M10.65 10.65l1.75 1.75'), P('M12.4 3.6l-1.75 1.75'), P('M5.35 10.65L3.6 12.4')],
  'technical': [P('M5.5 4.25L1.75 8l3.75 3.75'), P('M10.5 4.25L14.25 8l-3.75 3.75')],
  'keyboard': [R(1.75, 3.75, 12.5, 8.5, 1.75), P('M4.5 6.5h.01'), P('M7 6.5h.01'), P('M9.5 6.5h.01'), P('M12 6.5h-.5'), P('M5 9.5h6')],
} satisfies Record<string, Part[]>;

export type IconName = keyof typeof ICONS;

export interface IconProps extends React.SVGProps<SVGSVGElement> {
  /** One of the Setshine glyphs. */
  name: IconName;
  /** Pixel size; the glyphs are drawn for 16 and scale cleanly to 12–24. */
  size?: number;
  /** Accessible name. Omit for decorative icons (the default: aria-hidden). */
  title?: string;
}

/** A Setshine glyph drawn in currentColor. */
export function Icon({ name, size = 16, title, className, ...rest }: IconProps) {
  const parts: Part[] = (ICONS as Record<string, Part[]>)[name] || [];
  return (
    <svg
      viewBox="0 0 16 16" width={size} height={size} fill="none" stroke="currentColor" strokeWidth={1.5}
      strokeLinecap="round" strokeLinejoin="round"
      className={['ss-icon', className].filter(Boolean).join(' ')}
      role={title ? 'img' : undefined} aria-hidden={title ? undefined : true} aria-label={title}
      focusable="false" {...rest}
    >
      {parts.map((p, i) =>
        'd' in p ? <path key={i} d={p.d} /> :
        'c' in p ? <circle key={i} cx={p.c[0]} cy={p.c[1]} r={p.c[2]} fill={p.fill ? 'currentColor' : 'none'} stroke={p.fill ? 'none' : undefined} /> :
        <rect key={i} x={p.r[0]} y={p.r[1]} width={p.r[2]} height={p.r[3]} rx={p.r[4]} />,
      )}
    </svg>
  );
}

/** The Setshine mark: a sun setting on its own reflection. Inherits currentColor unless `tone="brand"`. */
export function Mark({ size = 20, tone = 'brand' }: { size?: number; tone?: 'brand' | 'ink' }) {
  return (
    <svg viewBox="0 0 24 24" width={size} height={size} aria-hidden="true" className={'ss-mark ss-mark-' + tone}>
      <path className="ss-mark-sun" d="M5 14a7 7 0 0 1 14 0z" />
      <rect className="ss-mark-line" x="2" y="15.5" width="20" height="1.75" rx="0.875" />
      <rect className="ss-mark-line ss-mark-r1" x="6" y="18.75" width="12" height="1.75" rx="0.875" />
      <rect className="ss-mark-line ss-mark-r2" x="9.5" y="22" width="5" height="1.75" rx="0.875" />
    </svg>
  );
}
