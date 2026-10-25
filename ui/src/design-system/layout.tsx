import * as React from 'react';
import { Icon, IconName, Mark } from './icons';
import { cx, Button, Dialog, IconButton, Tooltip } from './primitives';

/* ───────── AppShell ───────── */
export interface AppShellProps {
  /** Usually a <Sidebar/>. */
  sidebar: React.ReactNode;
  /** Workspace toolbar content, laid into the titlebar (right of the traffic lights). */
  toolbar?: React.ReactNode;
  children: React.ReactNode;
  /** Optional right-hand panel: model, conversation details, memory refs, tool activity. */
  contextPanel?: React.ReactNode;
  contextOpen?: boolean;
  /** Collapse state of the sidebar (mirrors Sidebar's prop). */
  sidebarCollapsed?: boolean;
  /** Fixed height for embedding (previews); default fills the viewport. */
  height?: number | string;
}
export function AppShell({ sidebar, toolbar, children, contextPanel, contextOpen, sidebarCollapsed, height }: AppShellProps) {
  return (
    <div className={cx('ss-shell', sidebarCollapsed && 'is-collapsed', !!contextPanel && contextOpen && 'has-context')} style={{ height }}>
      <div className="ss-shell-side">{sidebar}</div>
      <div className="ss-shell-main">
        <header className="ss-shell-bar">{toolbar}</header>
        <main className="ss-shell-content">{children}</main>
      </div>
      {contextPanel && contextOpen && <aside className="ss-shell-context" aria-label="Context">{contextPanel}</aside>}
    </div>
  );
}

/* ───────── Sidebar ───────── */
export type NavId = 'voice' | 'history' | 'explore' | 'memory' | 'automation' | 'settings';
export const NAV: { id: NavId; label: string; icon: IconName; shortcut?: string }[] = [
  { id: 'voice', label: 'Voice', icon: 'voice', shortcut: '⌘1' },
  { id: 'history', label: 'History', icon: 'history', shortcut: '⌘2' },
  { id: 'explore', label: 'Explore', icon: 'explore', shortcut: '⌘3' },
  { id: 'memory', label: 'Memory', icon: 'memory', shortcut: '⌘4' },
  { id: 'automation', label: 'Automation', icon: 'automation', shortcut: '⌘5' },
];
export interface Conversation { id: string; title: string; /** "2h", "Mon" */ when?: string }
export interface SidebarProps {
  active: NavId;
  onNavigate: (id: NavId) => void;
  onNewConversation: () => void;
  collapsed?: boolean;
  onToggleCollapsed?: () => void;
  /** Recent conversations (newest first). Omit while loading; [] shows nothing. */
  recents?: Conversation[];
  activeConversation?: string;
  onOpenConversation?: (id: string) => void;
  /** Badge count on Automation for actions awaiting approval. */
  pendingApprovals?: number;
}
export function Sidebar({ active, onNavigate, onNewConversation, collapsed, onToggleCollapsed, recents, activeConversation, onOpenConversation, pendingApprovals }: SidebarProps) {
  const item = (n: { id: NavId; label: string; icon: IconName; shortcut?: string }) => {
    const el = (
      <button key={n.id} type="button" className={cx('ss-nav', active === n.id && 'is-active')} aria-current={active === n.id ? 'page' : undefined}
        aria-label={collapsed ? n.label : undefined} onClick={() => onNavigate(n.id)}>
        <Icon name={n.icon} />
        {!collapsed && <span className="ss-nav-label">{n.label}</span>}
        {n.id === 'automation' && !!pendingApprovals && <span className="ss-nav-count" aria-label={pendingApprovals + ' awaiting approval'}>{pendingApprovals}</span>}
      </button>
    );
    return collapsed ? <Tooltip key={n.id} content={n.label} shortcut={n.shortcut} side="right">{el}</Tooltip> : el;
  };
  return (
    <nav className={cx('ss-sidebar', collapsed && 'is-collapsed')} aria-label="Setshine">
      <div className="ss-sidebar-top">
        <span className="ss-brand"><Mark size={20} />{!collapsed && <span className="ss-wordmark">Setshine</span>}</span>
        {onToggleCollapsed && <IconButton icon="sidebar" label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} size="sm" tooltip shortcut="⌘\" onClick={onToggleCollapsed} className="ss-sidebar-toggle" />}
      </div>
      {collapsed
        ? <Tooltip content="New conversation" shortcut="⌘N" side="right"><IconButton icon="plus" label="New conversation" variant="secondary" onClick={onNewConversation} className="ss-sidebar-new" /></Tooltip>
        : <Button icon="plus" variant="secondary" onClick={onNewConversation} className="ss-sidebar-new">New conversation<kbd className="ss-kbd">⌘N</kbd></Button>}
      <div className="ss-nav-list">{NAV.map(item)}</div>
      {!collapsed && recents && recents.length > 0 && (
        <div className="ss-recents">
          <div className="ss-eyebrow">Recent</div>
          {recents.map(c => (
            <button key={c.id} type="button" className={cx('ss-recent', activeConversation === c.id && 'is-active')}
              aria-current={activeConversation === c.id ? 'true' : undefined} onClick={() => onOpenConversation?.(c.id)}>
              <span className="ss-recent-title">{c.title}</span>{c.when && <span className="ss-recent-when">{c.when}</span>}
            </button>
          ))}
        </div>
      )}
      <div className="ss-sidebar-foot">{item({ id: 'settings', label: 'Settings', icon: 'settings', shortcut: '⌘,' })}</div>
    </nav>
  );
}

/* ───────── SettingsRow & SettingsGroup ───────── */
export interface SettingsRowProps {
  title: string;
  description?: React.ReactNode;
  /** The control: Switch (hideLabel), Select (hideLabel), Button, or a StatusIndicator for read-only rows. */
  children?: React.ReactNode;
  /** id of the control, so the title labels it. */
  htmlFor?: string;
  /** Stack the control under the text (wide inputs, sliders). */
  stacked?: boolean;
  disabled?: boolean;
}
export function SettingsRow({ title, description, children, htmlFor, stacked, disabled }: SettingsRowProps) {
  const T: any = htmlFor ? 'label' : 'div';
  return (
    <div className={cx('ss-srow', stacked && 'is-stacked', disabled && 'is-disabled')}>
      <div className="ss-srow-text">
        <T className="ss-srow-title" htmlFor={htmlFor}>{title}</T>
        {description && <div className="ss-srow-desc">{description}</div>}
      </div>
      {children && <div className="ss-srow-control">{children}</div>}
    </div>
  );
}
export interface SettingsGroupProps { title?: string; description?: React.ReactNode; children: React.ReactNode }
export function SettingsGroup({ title, description, children }: SettingsGroupProps) {
  const id = React.useId();
  return (
    <section className="ss-sgroup" aria-labelledby={title ? id : undefined}>
      {title && <h3 className="ss-sgroup-title" id={id}>{title}</h3>}
      {description && <p className="ss-sgroup-desc">{description}</p>}
      <div className="ss-sgroup-rows">{children}</div>
    </section>
  );
}

/* ───────── PermissionDialog ───────── */
export interface PermissionDialogProps {
  open: boolean;
  /** Verb phrase: "Open application", "Move files to Trash". */
  action: string;
  /** What it acts on: "Visual Studio Code", "3 files in ~/Downloads". */
  target: React.ReactNode;
  /** One or two sentences: why Setshine wants to do this, in plain words. */
  explanation: React.ReactNode;
  /** sensitive: deletes, sends, or changes something hard to undo — warning tone, explicit confirm label. */
  sensitive?: boolean;
  /** The real execution status after confirming. */
  status?: 'idle' | 'running' | 'failed';
  /** Shown when status is failed. */
  error?: string;
  /** macOS permission the action needs and whether it is actually granted. */
  systemPermission?: { name: string; granted: boolean; onOpenSettings?: () => void };
  /** Allow this action without asking again for this target. Omit to hide the option. */
  remember?: boolean;
  onRememberChange?: (v: boolean) => void;
  onConfirm: () => void;
  onCancel: () => void;
  inline?: boolean;
}
export function PermissionDialog({ open, action, target, explanation, sensitive, status = 'idle', error, systemPermission, remember, onRememberChange, onConfirm, onCancel, inline }: PermissionDialogProps) {
  const blocked = systemPermission && !systemPermission.granted;
  return (
    <Dialog open={open} onClose={onCancel} inline={inline} size="sm" busy={status === 'running'}
      icon={sensitive ? 'alert' : 'automation'} tone={sensitive ? 'warning' : 'neutral'}
      title="Setshine wants to act on your Mac"
      footer={<>
        <Button variant="secondary" onClick={onCancel} disabled={status === 'running'} data-autofocus={sensitive || undefined}>Don't allow</Button>
        <Button variant={sensitive ? 'danger' : 'primary'} onClick={onConfirm} loading={status === 'running'} disabled={blocked}>
          {status === 'failed' ? 'Try again' : sensitive ? action : 'Allow'}
        </Button>
      </>}>
      <dl className="ss-perm">
        <div><dt>Action</dt><dd className="ss-perm-action">{action}</dd></div>
        <div><dt>Target</dt><dd className="ss-perm-target">{target}</dd></div>
      </dl>
      <p className="ss-perm-why">{explanation}</p>
      {systemPermission && (
        <div className={cx('ss-perm-sys', blocked ? 'is-missing' : 'is-granted')}>
          <Icon name={blocked ? 'lock' : 'check-circle'} size={14} />
          <span>{systemPermission.name}: {blocked ? 'not granted in System Settings' : 'granted'}</span>
          {blocked && systemPermission.onOpenSettings && <button type="button" className="ss-link" onClick={systemPermission.onOpenSettings}>Open System Settings</button>}
        </div>
      )}
      {status === 'failed' && error && <div className="ss-perm-error" role="alert"><Icon name="x-circle" size={14} />{error}</div>}
      {remember !== undefined && !sensitive && (
        <label className="ss-check"><input type="checkbox" checked={remember} onChange={e => onRememberChange?.(e.target.checked)} />Always allow for {target}</label>
      )}
    </Dialog>
  );
}
