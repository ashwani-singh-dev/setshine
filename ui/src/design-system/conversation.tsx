import * as React from 'react';
import { Icon, IconName } from './icons';
import { cx, Button, IconButton, Tooltip } from './primitives';

/* ───────── MessageBubble ───────── */
export interface MessageBubbleProps {
  role: 'user' | 'assistant';
  children: React.ReactNode;
  /** Shown on hover/focus for assistant, always under a failed user message. "9:41 PM". */
  time?: string;
  /** user only: the message was spoken (shows a mic glyph beside the time). */
  spoken?: boolean;
  /** Plain text to copy; enables the Copy action on assistant messages. */
  copyText?: string;
  onRetry?: () => void;
  /** user only: sending failed. */
  failed?: boolean;
}
export function MessageBubble({ role, children, time, spoken, copyText, onRetry, failed }: MessageBubbleProps) {
  const [copied, setCopied] = React.useState(false);
  const copy = async () => {
    if (!copyText) return;
    try { await navigator.clipboard.writeText(copyText); setCopied(true); window.setTimeout(() => setCopied(false), 1600); } catch { /* clipboard denied: leave the label unchanged */ }
  };
  if (role === 'user')
    return (
      <div className={cx('ss-msg', 'ss-msg-user', failed && 'is-failed')}>
        <div className="ss-msg-bubble">{children}</div>
        {(time || failed) && (
          <div className="ss-msg-meta">
            {spoken && <Icon name="mic" size={12} title="Spoken" />}
            {failed ? <><Icon name="alert" size={12} /><span>Not sent</span>{onRetry && <button type="button" className="ss-link" onClick={onRetry}>Retry</button>}</> : <time>{time}</time>}
          </div>
        )}
      </div>
    );
  return (
    <div className="ss-msg ss-msg-assistant">
      <div className="ss-msg-text">{children}</div>
      <div className="ss-msg-actions">
        {copyText && <Tooltip content={copied ? 'Copied' : 'Copy'}><IconButton icon={copied ? 'check' : 'copy'} label={copied ? 'Copied' : 'Copy response'} size="sm" onClick={copy} /></Tooltip>}
        {onRetry && <Tooltip content="Retry"><IconButton icon="retry" label="Retry response" size="sm" onClick={onRetry} /></Tooltip>}
        {time && <time className="ss-msg-time">{time}</time>}
      </div>
    </div>
  );
}

/* ───────── StreamingMessage ───────── */
export interface StreamingMessageProps {
  /** Text received so far. */
  text: string;
  /** streaming: tokens arriving · done · stopped: you pressed Stop · interrupted: you spoke over it — the unspoken remainder is dropped */
  state: 'streaming' | 'done' | 'stopped' | 'interrupted';
  onStop?: () => void;
  /** Speech playback is following this text (shows "Speaking"). */
  speaking?: boolean;
}
export function StreamingMessage({ text, state, onStop, speaking }: StreamingMessageProps) {
  return (
    <div className={cx('ss-msg', 'ss-msg-assistant', 'ss-stream', 'is-' + state)} aria-live={state === 'streaming' ? 'polite' : undefined} aria-busy={state === 'streaming'}>
      <div className="ss-msg-text">{text}{state === 'streaming' && <span className="ss-caret" aria-hidden="true" />}</div>
      {state === 'streaming' && onStop && (
        <div className="ss-msg-actions is-visible">
          <Button size="sm" variant="secondary" icon="stop" onClick={onStop}>{speaking ? 'Stop speaking' : 'Stop'}</Button>
          {speaking && <span className="ss-stream-note"><Icon name="speaker" size={12} />Speaking · say anything to interrupt</span>}
        </div>
      )}
      {(state === 'stopped' || state === 'interrupted') && (
        <div className="ss-stream-cut">
          <Icon name={state === 'interrupted' ? 'mic' : 'stop'} size={12} />
          {state === 'interrupted' ? 'Interrupted — you started speaking' : 'Stopped'}
        </div>
      )}
    </div>
  );
}

/* ───────── ActivityTimeline ───────── */
export type ActivityStatus = 'proposed' | 'awaiting' | 'running' | 'succeeded' | 'failed' | 'declined';
export interface ActivityItem { id: string; /** "Open application" */ action: string; /** "Visual Studio Code" */ target?: string; status: ActivityStatus; time?: string; /** Failure reason or result, one line, non-sensitive. */ detail?: string }
export interface ActivityTimelineProps { items: ActivityItem[]; /** Opens the PermissionDialog for an awaiting item. */ onReview?: (id: string) => void; /** Tighter variant for inside the conversation column. */ compact?: boolean }
const ACT: Record<ActivityStatus, { icon: IconName; word: string }> = {
  proposed: { icon: 'automation', word: 'Proposed' },
  awaiting: { icon: 'alert', word: 'Waiting for you' },
  running: { icon: 'activity', word: 'Running' },
  succeeded: { icon: 'check', word: 'Done' },
  failed: { icon: 'x', word: 'Failed' },
  declined: { icon: 'x', word: 'You declined' },
};
export function ActivityTimeline({ items, onReview, compact }: ActivityTimelineProps) {
  return (
    <ol className={cx('ss-timeline', compact && 'is-compact')} aria-label="Tool activity">
      {items.map(it => (
        <li key={it.id} className={cx('ss-tl-item', 'is-' + it.status)}>
          <span className="ss-tl-node" aria-hidden="true">{it.status === 'running' ? <span className="ss-spinner" /> : <Icon name={ACT[it.status].icon} size={12} />}</span>
          <div className="ss-tl-body">
            <div className="ss-tl-line">
              <span className="ss-tl-action">{it.action}</span>
              {it.target && <span className="ss-tl-target">{it.target}</span>}
            </div>
            <div className="ss-tl-meta">
              <span className="ss-tl-word">{ACT[it.status].word}</span>
              {it.time && <><span aria-hidden="true">·</span><time>{it.time}</time></>}
              {it.detail && <><span aria-hidden="true">·</span><span>{it.detail}</span></>}
            </div>
          </div>
          {it.status === 'awaiting' && onReview && <Button size="sm" variant="secondary" onClick={() => onReview(it.id)}>Review</Button>}
        </li>
      ))}
    </ol>
  );
}

/* ───────── ModeSelector ───────── */
export type ModeId = 'companion' | 'deep' | 'tutor' | 'brainstorm' | 'technical';
export interface Mode { id: ModeId | string; label: string; description: string; icon: IconName }
export const MODES: Mode[] = [
  { id: 'companion', label: 'Companion', icon: 'companion', description: 'Easy back-and-forth. Short answers, follows your lead.' },
  { id: 'deep', label: 'Deep Thinking', icon: 'deep', description: 'Slower and more thorough. Weighs trade-offs before answering.' },
  { id: 'tutor', label: 'Tutor', icon: 'tutor', description: 'Teaches step by step and checks what you understood.' },
  { id: 'brainstorm', label: 'Brainstorming', icon: 'brainstorm', description: 'Many ideas, quickly. Builds on yours instead of judging them.' },
  { id: 'technical', label: 'Technical', icon: 'technical', description: 'Precise and code-first. Assumes you know the basics.' },
];
export interface ModeSelectorProps { value: string; onChange: (id: string) => void; modes?: Mode[]; /** icons: icon-only pills with tooltips (narrow windows). */ compact?: boolean; /** Hide the description line. */ hideDescription?: boolean }
export function ModeSelector({ value, onChange, modes = MODES, compact, hideDescription }: ModeSelectorProps) {
  const refs = React.useRef<Array<HTMLButtonElement | null>>([]);
  const idx = Math.max(0, modes.findIndex(m => m.id === value));
  const current = modes[idx];
  const onKey = (e: React.KeyboardEvent, i: number) => {
    const d = e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -1 : 0;
    if (!d) return;
    e.preventDefault();
    const n = (i + d + modes.length) % modes.length;
    onChange(modes[n].id); refs.current[n]?.focus();
  };
  const descId = React.useId();
  return (
    <div className="ss-modes">
      <div role="radiogroup" aria-label="Conversation mode" aria-describedby={hideDescription ? undefined : descId} className={cx('ss-modes-row', compact && 'is-compact')}>
        {modes.map((m, i) => {
          const pill = (
            <button key={m.id} ref={el => { refs.current[i] = el; }} type="button" role="radio" aria-checked={m.id === current.id}
              aria-label={compact ? m.label : undefined} tabIndex={m.id === current.id ? 0 : -1}
              className={cx('ss-mode', m.id === current.id && 'is-selected')} onClick={() => onChange(m.id)} onKeyDown={e => onKey(e, i)}>
              <Icon name={m.icon} size={14} />{!compact && <span>{m.label}</span>}
            </button>
          );
          return compact ? <Tooltip key={m.id} content={m.label}>{pill}</Tooltip> : pill;
        })}
      </div>
      {!hideDescription && <p id={descId} className="ss-modes-desc">{current.description} <span className="ss-modes-note">Modes shape how Setshine responds — the model stays the same.</span></p>}
    </div>
  );
}

/* ───────── Composer ───────── */
export interface ComposerProps {
  value: string;
  onChange: (v: string) => void;
  /** Enter sends; Shift+Enter adds a line. */
  onSubmit: (v: string) => void;
  /** off: mic closed · listening: mic open · muted: hands-free session, mic muted · unavailable: no permission or no device */
  mic?: 'off' | 'listening' | 'muted' | 'unavailable';
  onMicToggle?: () => void;
  /** A response is generating — the send button becomes Stop. */
  busy?: boolean;
  onStop?: () => void;
  placeholder?: string;
  disabled?: boolean;
  /** Chips at the left of the toolbar: ModeSelector (compact) or ModelSelector. */
  toolbar?: React.ReactNode;
}
export function Composer({ value, onChange, onSubmit, mic = 'off', onMicToggle, busy, onStop, placeholder = 'Message Setshine…', disabled, toolbar }: ComposerProps) {
  const ta = React.useRef<HTMLTextAreaElement>(null);
  React.useLayoutEffect(() => {
    const el = ta.current; if (!el) return;
    el.style.height = 'auto'; el.style.height = Math.min(el.scrollHeight, 180) + 'px';
  }, [value]);
  const send = () => { const v = value.trim(); if (v && !busy && !disabled) onSubmit(v); };
  const micLabel = mic === 'listening' ? 'Stop listening' : mic === 'muted' ? 'Unmute microphone' : mic === 'unavailable' ? 'Microphone unavailable' : 'Start listening';
  return (
    <div className={cx('ss-composer', disabled && 'is-disabled')}>
      <textarea
        ref={ta} rows={1} value={value} placeholder={placeholder} disabled={disabled} aria-label="Message"
        onChange={e => onChange(e.target.value)}
        onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(); } }}
      />
      <div className="ss-composer-bar">
        <div className="ss-composer-tools">{toolbar}</div>
        <div className="ss-composer-actions">
          {onMicToggle && (
            <IconButton icon={mic === 'muted' || mic === 'unavailable' ? 'mic-off' : 'mic'} label={micLabel} tooltip shortcut="⌥Space"
              active={mic === 'listening'} disabled={mic === 'unavailable'} onClick={onMicToggle}
              className={cx('ss-composer-mic', 'is-' + mic)} />
          )}
          {busy
            ? <IconButton icon="stop" label="Stop generating" variant="secondary" size="lg" onClick={onStop} tooltip shortcut="Esc" />
            : <IconButton icon="send" label="Send" variant="primary" size="lg" disabled={!value.trim() || disabled} onClick={send} />}
        </div>
      </div>
    </div>
  );
}
