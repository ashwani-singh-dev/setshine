import * as React from 'react';
import { cx } from './primitives';

export type VoiceState = 'idle' | 'listening' | 'transcribing' | 'thinking' | 'speaking' | 'interrupted' | 'error';

const ORB_LABEL: Record<VoiceState, string> = {
  idle: 'Ready', listening: 'Listening', transcribing: 'Transcribing', thinking: 'Thinking',
  speaking: 'Speaking', interrupted: 'Interrupted', error: 'Voice unavailable',
};

export interface VoiceOrbProps {
  /** The real pipeline state. Never set "thinking" to look busy. */
  state: VoiceState;
  /** 0–1 audio level: mic RMS while listening, playback RMS while speaking. Omit when no audio data — the orb then holds still. */
  level?: number;
  /** Diameter of the sun in px (the reflection adds ~40% below). */
  size?: number;
  /** Optional click handler — the orb doubles as a push-to-talk target. */
  onClick?: () => void;
}

/**
 * The Setshine sun: it rises when Setshine listens, sits on the horizon while idle,
 * dips when interrupted. Ripples below the horizon are its reflection and carry the audio level.
 */
export function VoiceOrb({ state, level, size = 168, onClick }: VoiceOrbProps) {
  const lv = typeof level === 'number' && isFinite(level) ? Math.max(0, Math.min(1, level)) : 0;
  const live = (state === 'listening' || state === 'speaking') && typeof level === 'number';
  const style = { '--ss-orb': size + 'px', '--ss-level': live ? lv.toFixed(3) : '0' } as React.CSSProperties;
  const Tag: any = onClick ? 'button' : 'div';
  return (
    <Tag
      className={cx('ss-orb', 'ss-orb-' + state, live && 'is-live')} style={style}
      role={onClick ? undefined : 'img'} type={onClick ? 'button' : undefined}
      aria-label={'Setshine voice: ' + ORB_LABEL[state]} onClick={onClick}
    >
      <span className="ss-orb-halo" />
      <span className="ss-orb-sky">
        <span className="ss-orb-sun"><span className="ss-orb-sheen" /></span>
      </span>
      <span className="ss-orb-horizon" />
      <span className="ss-orb-water">
        <span className="ss-orb-ripple" style={{ '--i': 0 } as React.CSSProperties} />
        <span className="ss-orb-ripple" style={{ '--i': 1 } as React.CSSProperties} />
        <span className="ss-orb-ripple" style={{ '--i': 2 } as React.CSSProperties} />
        <span className="ss-orb-ripple" style={{ '--i': 3 } as React.CSSProperties} />
      </span>
    </Tag>
  );
}

export interface AudioVisualizerProps {
  /** Recent levels, 0–1, oldest first (e.g. RMS per 50ms frame). Empty or omitted = no audio data: a flat line. */
  levels?: number[];
  /** Bars to draw; the newest `bars` levels are used. */
  bars?: number;
  /** mic: listening input (accent) · playback: Setshine speaking (tide) */
  source?: 'mic' | 'playback';
  /** Paused playback or muted mic: bars freeze and dim. */
  paused?: boolean;
  height?: number;
  /** Accessible description; decorative (hidden) when omitted. */
  label?: string;
}
/** Level meter drawn only from real audio levels — mirrored bars, newest on the right. */
export function AudioVisualizer({ levels = [], bars = 32, source = 'mic', paused, height = 32, label }: AudioVisualizerProps) {
  const data = levels.slice(-bars);
  const pad = bars - data.length;
  return (
    <div className={cx('ss-viz', 'ss-viz-' + source, paused && 'is-paused', !levels.length && 'is-empty')} style={{ height }}
      role={label ? 'img' : undefined} aria-label={label} aria-hidden={label ? undefined : true}>
      {Array.from({ length: bars }, (_, i) => {
        const v = i < pad ? 0 : Math.max(0, Math.min(1, data[i - pad] || 0));
        return <span key={i} className="ss-viz-bar" style={{ height: Math.max(2, v * height) }} />;
      })}
    </div>
  );
}
