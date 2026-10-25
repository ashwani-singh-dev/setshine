import * as React from 'react';
import { Icon, IconName } from './icons';

export const cx = (...c: Array<string | false | null | undefined>) => c.filter(Boolean).join(' ');

/* ───────── Button ───────── */
export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  /** primary: the one thing this view is for (≤1 per view) · secondary: default · ghost: toolbars and rows · danger: destructive confirmation */
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger';
  size?: 'sm' | 'md' | 'lg';
  /** Leading glyph. */
  icon?: IconName;
  /** Trailing glyph (chevrons, external). */
  iconRight?: IconName;
  /** Shows a spinner, keeps the width, sets aria-busy and blocks clicks. */
  loading?: boolean;
}
export function Button({ variant = 'secondary', size = 'md', icon, iconRight, loading, disabled, className, children, ...rest }: ButtonProps) {
  return (
    <button
      type="button" {...rest} disabled={disabled || loading} aria-busy={loading || undefined}
      className={cx('ss-btn', 'ss-btn-' + variant, 'ss-btn-' + size, loading && 'is-loading', className)}
    >
      {loading && <span className="ss-spinner" aria-hidden="true" />}
      {icon && <Icon name={icon} size={size === 'sm' ? 14 : 16} />}
      {children != null && <span className="ss-btn-label">{children}</span>}
      {iconRight && <Icon name={iconRight} size={14} />}
    </button>
  );
}

/* ───────── IconButton ───────── */
export interface IconButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  icon: IconName;
  /** Required accessible name; also the tooltip text when `tooltip` is on. */
  label: string;
  variant?: 'ghost' | 'secondary' | 'primary' | 'danger';
  size?: 'sm' | 'md' | 'lg';
  /** Toggle state (mute, sidebar open). Sets aria-pressed. */
  active?: boolean;
  /** Wrap in a Tooltip showing `label` (and `shortcut`). */
  tooltip?: boolean;
  shortcut?: string;
}
export const IconButton = React.forwardRef<HTMLButtonElement, IconButtonProps>(function IconButton(
  { icon, label, variant = 'ghost', size = 'md', active, tooltip, shortcut, className, ...rest }, ref) {
  const btn = (
    <button
      ref={ref} type="button" aria-label={label} aria-pressed={active === undefined ? undefined : active} {...rest}
      className={cx('ss-iconbtn', 'ss-btn-' + variant, 'ss-iconbtn-' + size, active && 'is-active', className)}
    >
      <Icon name={icon} size={size === 'sm' ? 14 : size === 'lg' ? 18 : 16} />
    </button>
  );
  return tooltip ? <Tooltip content={label} shortcut={shortcut}>{btn}</Tooltip> : btn;
});

/* ───────── Input ───────── */
export interface InputProps extends Omit<React.InputHTMLAttributes<HTMLInputElement>, 'size'> {
  label?: string;
  /** Helper line under the field. Replaced by `error` when present. */
  hint?: string;
  /** Validation message; sets aria-invalid and the danger edge. */
  error?: string;
  icon?: IconName;
  /** Trailing node inside the field (a unit, a clear button). */
  suffix?: React.ReactNode;
}
export function Input({ label, hint, error, icon, suffix, id, className, ...rest }: InputProps) {
  const auto = React.useId();
  const fid = id || auto;
  const hid = fid + '-hint';
  return (
    <div className={cx('ss-field', error && 'is-invalid', className)}>
      {label && <label className="ss-field-label" htmlFor={fid}>{label}</label>}
      <div className="ss-input">
        {icon && <Icon name={icon} />}
        <input id={fid} aria-invalid={error ? true : undefined} aria-describedby={hint || error ? hid : undefined} {...rest} />
        {suffix}
      </div>
      {(error || hint) && <div id={hid} className={cx('ss-field-hint', error && 'is-error')}>{error && <Icon name="alert" size={12} />}{error || hint}</div>}
    </div>
  );
}

/* ───────── Switch ───────── */
export interface SwitchProps { checked: boolean; onChange: (next: boolean) => void; label: string; disabled?: boolean; id?: string; /** Hide the visible label (SettingsRow supplies it). */ hideLabel?: boolean }
export function Switch({ checked, onChange, label, disabled, id, hideLabel }: SwitchProps) {
  return (
    <button
      id={id} type="button" role="switch" aria-checked={checked} aria-label={hideLabel ? label : undefined} disabled={disabled}
      className={cx('ss-switch', checked && 'is-on')} onClick={() => onChange(!checked)}
    >
      <span className="ss-switch-track"><span className="ss-switch-thumb" /></span>
      {!hideLabel && <span className="ss-switch-label">{label}</span>}
    </button>
  );
}

/* ───────── outside-click / escape helper ───────── */
function useDismiss(open: boolean, refs: React.RefObject<HTMLElement>[], onDismiss: () => void) {
  React.useEffect(() => {
    if (!open) return;
    const down = (e: MouseEvent) => { if (!refs.some(r => r.current && r.current.contains(e.target as Node))) onDismiss(); };
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape') { e.stopPropagation(); onDismiss(); } };
    document.addEventListener('mousedown', down);
    document.addEventListener('keydown', key);
    return () => { document.removeEventListener('mousedown', down); document.removeEventListener('keydown', key); };
  }, [open]);
}

/* ───────── Select ───────── */
export interface SelectOption { value: string; label: string; description?: string; disabled?: boolean; icon?: IconName }
export interface SelectProps { label?: string; value: string; options: SelectOption[]; onChange: (value: string) => void; placeholder?: string; disabled?: boolean; id?: string; width?: number | string; hideLabel?: boolean }
export function Select({ label, value, options, onChange, placeholder = 'Choose…', disabled, id, width, hideLabel }: SelectProps) {
  const auto = React.useId();
  const fid = id || auto;
  const [open, setOpen] = React.useState(false);
  const [hi, setHi] = React.useState(0);
  const btn = React.useRef<HTMLButtonElement>(null);
  const list = React.useRef<HTMLUListElement>(null);
  const current = options.find(o => o.value === value);
  const close = () => { setOpen(false); btn.current?.focus(); };
  useDismiss(open, [btn, list], () => setOpen(false));
  React.useEffect(() => { if (open) { setHi(Math.max(0, options.findIndex(o => o.value === value))); list.current?.focus(); } }, [open]);
  const move = (d: number) => {
    let i = hi;
    for (let n = 0; n < options.length; n++) { i = (i + d + options.length) % options.length; if (!options[i].disabled) break; }
    setHi(i);
  };
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); move(1); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); move(-1); }
    else if (e.key === 'Home') { e.preventDefault(); setHi(0); }
    else if (e.key === 'End') { e.preventDefault(); setHi(options.length - 1); }
    else if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); const o = options[hi]; if (o && !o.disabled) { onChange(o.value); close(); } }
    else if (e.key === 'Escape') { e.preventDefault(); close(); }
    else if (e.key === 'Tab') setOpen(false);
  };
  return (
    <div className="ss-field ss-select" style={{ width }}>
      {label && <label className={cx('ss-field-label', hideLabel && 'ss-sr')} id={fid + '-l'} htmlFor={fid}>{label}</label>}
      <button
        ref={btn} id={fid} type="button" className="ss-select-trigger" disabled={disabled}
        aria-haspopup="listbox" aria-expanded={open} aria-labelledby={label ? fid + '-l ' + fid : undefined}
        onClick={() => setOpen(o => !o)}
        onKeyDown={e => { if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); setOpen(true); } }}
      >
        {current?.icon && <Icon name={current.icon} />}
        <span className={cx('ss-select-value', !current && 'is-placeholder')}>{current ? current.label : placeholder}</span>
        <Icon name="chevron-down" size={14} />
      </button>
      {open && (
        <ul
          ref={list} role="listbox" tabIndex={-1} className="ss-menu ss-select-menu" aria-labelledby={label ? fid + '-l' : undefined}
          aria-activedescendant={fid + '-o' + hi} onKeyDown={onKey}
        >
          {options.map((o, i) => (
            <li
              key={o.value} id={fid + '-o' + i} role="option" aria-selected={o.value === value} aria-disabled={o.disabled || undefined}
              className={cx('ss-menu-item', i === hi && 'is-highlighted')}
              onMouseEnter={() => setHi(i)} onClick={() => { if (!o.disabled) { onChange(o.value); close(); } }}
            >
              {o.icon && <Icon name={o.icon} />}
              <span className="ss-menu-text"><span>{o.label}</span>{o.description && <span className="ss-menu-desc">{o.description}</span>}</span>
              {o.value === value && <Icon name="check" size={14} className="ss-menu-check" />}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/* ───────── Tooltip ───────── */
export interface TooltipProps { content: React.ReactNode; /** Shown as a keycap, e.g. "⌘N". */ shortcut?: string; side?: 'top' | 'bottom' | 'right'; children: React.ReactElement; /** Force visible (documentation). */ open?: boolean }
export function Tooltip({ content, shortcut, side = 'top', children, open: forced }: TooltipProps) {
  const [open, setOpen] = React.useState(false);
  const t = React.useRef<number>();
  const id = React.useId();
  const show = (delay: number) => { window.clearTimeout(t.current); t.current = window.setTimeout(() => setOpen(true), delay); };
  const hide = () => { window.clearTimeout(t.current); setOpen(false); };
  React.useEffect(() => () => window.clearTimeout(t.current), []);
  const visible = forced ?? open;
  return (
    <span className="ss-tip-anchor" onMouseEnter={() => show(450)} onMouseLeave={hide} onFocus={() => show(0)} onBlur={hide}
      onKeyDown={e => { if (e.key === 'Escape') hide(); }}>
      {React.cloneElement(children, { 'aria-describedby': visible ? id : undefined })}
      {visible && (
        <span role="tooltip" id={id} className={cx('ss-tip', 'ss-tip-' + side)}>
          {content}{shortcut && <kbd className="ss-kbd">{shortcut}</kbd>}
        </span>
      )}
    </span>
  );
}

/* ───────── Popover ───────── */
export interface PopoverProps {
  /** The element that opens it — receives onClick, aria-expanded, aria-haspopup. */
  trigger: React.ReactElement;
  children: React.ReactNode | ((close: () => void) => React.ReactNode);
  align?: 'start' | 'end';
  side?: 'bottom' | 'top';
  /** Accessible name of the panel. */
  label: string;
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  width?: number;
}
export function Popover({ trigger, children, align = 'start', side = 'bottom', label, open: ctrl, onOpenChange, width }: PopoverProps) {
  const [inner, setInner] = React.useState(false);
  const open = ctrl ?? inner;
  const set = (v: boolean) => { if (ctrl === undefined) setInner(v); onOpenChange?.(v); };
  const wrap = React.useRef<HTMLSpanElement>(null);
  const panel = React.useRef<HTMLDivElement>(null);
  const close = () => { set(false); (wrap.current?.querySelector('[aria-haspopup]') as HTMLElement | null)?.focus(); };
  useDismiss(open, [wrap], close);
  React.useEffect(() => {
    if (open) (panel.current?.querySelector('[data-autofocus], button:not([disabled]), [href], input, [tabindex="0"]') as HTMLElement | null)?.focus();
  }, [open]);
  return (
    <span ref={wrap} className="ss-pop-anchor">
      {React.cloneElement(trigger, { onClick: () => set(!open), 'aria-expanded': open, 'aria-haspopup': 'dialog' })}
      {open && (
        <div ref={panel} role="dialog" aria-label={label} className={cx('ss-pop', 'ss-pop-' + align, 'ss-pop-' + side)} style={{ width }}>
          {typeof children === 'function' ? (children as (c: () => void) => React.ReactNode)(close) : children}
        </div>
      )}
    </span>
  );
}

/* ───────── StatusIndicator ───────── */
export type Status = 'available' | 'connecting' | 'loading' | 'not-installed' | 'not-configured' | 'unavailable' | 'error';
const STATUS_TEXT: Record<Status, string> = {
  available: 'Available', connecting: 'Connecting…', loading: 'Loading…', 'not-installed': 'Not installed',
  'not-configured': 'Not configured', unavailable: 'Unavailable', error: 'Error',
};
export interface StatusIndicatorProps { status: Status; /** Override the word (keep it short). */ label?: string; /** Dot only — the word becomes the accessible name. Use only where a tooltip or row text repeats it. */ compact?: boolean }
export function StatusIndicator({ status, label, compact }: StatusIndicatorProps) {
  const text = label || STATUS_TEXT[status];
  return (
    <span className={cx('ss-status', 'ss-status-' + status)} role="status" aria-label={compact ? text : undefined}>
      <span className="ss-status-dot" aria-hidden="true" />
      {!compact && <span className="ss-status-text">{text}</span>}
    </span>
  );
}

/* ───────── Skeleton ───────── */
export interface SkeletonProps { /** text: n lines · block: one rectangle · circle */ variant?: 'text' | 'block' | 'circle'; lines?: number; width?: number | string; height?: number | string; label?: string }
export function Skeleton({ variant = 'text', lines = 3, width, height, label = 'Loading' }: SkeletonProps) {
  if (variant === 'text')
    return <div className="ss-skel-lines" role="status" aria-label={label} style={{ width }}>{Array.from({ length: lines }, (_, i) => <span key={i} className="ss-skel" style={{ width: i === lines - 1 && lines > 1 ? '62%' : '100%' }} />)}</div>;
  return <span role="status" aria-label={label} className={cx('ss-skel', variant === 'circle' && 'ss-skel-circle')} style={{ width: width ?? (variant === 'circle' ? 32 : '100%'), height: height ?? (variant === 'circle' ? 32 : 64) }} />;
}

/* ───────── EmptyState ───────── */
export interface EmptyStateProps { icon?: IconName; title: string; description?: React.ReactNode; action?: React.ReactNode }
export function EmptyState({ icon = 'voice', title, description, action }: EmptyStateProps) {
  return (
    <div className="ss-empty">
      <span className="ss-empty-icon"><Icon name={icon} size={20} /></span>
      <h3 className="ss-empty-title">{title}</h3>
      {description && <p className="ss-empty-desc">{description}</p>}
      {action && <div className="ss-empty-action">{action}</div>}
    </div>
  );
}

/* ───────── ErrorState ───────── */
export interface ErrorStateProps { title: string; description?: React.ReactNode; /** The recovery that fixes it (Check microphone access, Choose another model). */ action?: React.ReactNode; secondaryAction?: React.ReactNode; /** A non-sensitive code for support, shown in mono. */ code?: string; /** inline: a banner inside a flow · panel: fills an empty section */ layout?: 'inline' | 'panel' }
export function ErrorState({ title, description, action, secondaryAction, code, layout = 'panel' }: ErrorStateProps) {
  return (
    <div className={cx('ss-error', 'ss-error-' + layout)} role="alert">
      <span className="ss-error-icon"><Icon name="alert" size={layout === 'panel' ? 20 : 16} /></span>
      <div className="ss-error-body">
        <div className="ss-error-title">{title}</div>
        {description && <div className="ss-error-desc">{description}</div>}
        {code && <code className="ss-error-code">{code}</code>}
        {(action || secondaryAction) && <div className="ss-error-actions">{action}{secondaryAction}</div>}
      </div>
    </div>
  );
}

/* ───────── Toast ───────── */
export interface ToastProps { tone?: 'neutral' | 'success' | 'warning' | 'danger' | 'info'; title: string; description?: React.ReactNode; action?: React.ReactNode; onDismiss?: () => void }
const TOAST_ICON: Record<string, IconName> = { neutral: 'info', info: 'info', success: 'check-circle', warning: 'alert', danger: 'x-circle' };
export function Toast({ tone = 'neutral', title, description, action, onDismiss }: ToastProps) {
  return (
    <div className={cx('ss-toast', 'ss-toast-' + tone)} role={tone === 'danger' ? 'alert' : 'status'}>
      <span className="ss-toast-icon"><Icon name={TOAST_ICON[tone]} /></span>
      <div className="ss-toast-body">
        <div className="ss-toast-title">{title}</div>
        {description && <div className="ss-toast-desc">{description}</div>}
      </div>
      {action}
      {onDismiss && <IconButton icon="x" label="Dismiss" size="sm" onClick={onDismiss} />}
    </div>
  );
}

/* ───────── Dialog ───────── */
export interface DialogProps {
  open: boolean;
  onClose: () => void;
  title: string;
  description?: React.ReactNode;
  children?: React.ReactNode;
  /** Buttons, right-aligned; put the confirming action last. */
  footer?: React.ReactNode;
  size?: 'sm' | 'md' | 'lg';
  /** Esc and scrim clicks are ignored while true (an action is running). */
  busy?: boolean;
  /** Render in place without the fixed scrim — for documentation and previews. */
  inline?: boolean;
  /** Leading glyph in a tinted well. */
  icon?: IconName;
  tone?: 'neutral' | 'warning' | 'danger';
}
export function Dialog({ open, onClose, title, description, children, footer, size = 'md', busy, inline, icon, tone = 'neutral' }: DialogProps) {
  const ref = React.useRef<HTMLDivElement>(null);
  const id = React.useId();
  React.useEffect(() => {
    if (!open || inline) return;
    const prev = document.activeElement as HTMLElement | null;
    const first = ref.current?.querySelector('[data-autofocus]') as HTMLElement | null
      || ref.current?.querySelector('button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])') as HTMLElement | null;
    first?.focus();
    return () => prev?.focus();
  }, [open]);
  if (!open) return null;
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === 'Escape' && !busy) { e.stopPropagation(); onClose(); }
    if (e.key === 'Tab' && ref.current) {
      const f = Array.from(ref.current.querySelectorAll<HTMLElement>('button:not([disabled]), [href], input:not([disabled]), select, textarea, [tabindex]:not([tabindex="-1"])'));
      if (!f.length) return;
      const a = f[0], z = f[f.length - 1];
      if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); }
      else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); }
    }
  };
  const box = (
    <div ref={ref} role="dialog" aria-modal={!inline} aria-labelledby={id + '-t'} aria-describedby={description ? id + '-d' : undefined}
      className={cx('ss-dialog', 'ss-dialog-' + size)} onKeyDown={onKey}>
      <div className="ss-dialog-head">
        {icon && <span className={cx('ss-dialog-icon', 'ss-tone-' + tone)}><Icon name={icon} size={18} /></span>}
        <div className="ss-dialog-titles">
          <h2 className="ss-dialog-title" id={id + '-t'}>{title}</h2>
          {description && <p className="ss-dialog-desc" id={id + '-d'}>{description}</p>}
        </div>
        {!busy && <IconButton icon="x" label="Close" size="sm" onClick={onClose} className="ss-dialog-x" />}
      </div>
      {children && <div className="ss-dialog-body">{children}</div>}
      {footer && <div className="ss-dialog-foot">{footer}</div>}
    </div>
  );
  if (inline) return <div className="ss-dialog-inline">{box}</div>;
  return <div className="ss-scrim" onMouseDown={e => { if (e.target === e.currentTarget && !busy) onClose(); }}>{box}</div>;
}
