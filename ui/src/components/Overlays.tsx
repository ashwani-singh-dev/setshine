import * as React from 'react';
import { Button, Dialog, Icon, Toast } from '../ds';
import { call } from '../api';
import { dismissToast, setState, toastError, useStore, type Approval } from '../store';

/** Route an error's recovery action to the place that fixes it. */
export function runAction(actionId: string | null | undefined) {
  switch (actionId) {
    case 'open_mic_settings': void call('open_settings_pane', 'microphone'); break;
    case 'open_models': setState({ nav: 'settings', settingsSection: 'models' }); break;
    case 'open_voice': setState({ nav: 'settings', settingsSection: 'voice' }); break;
    case 'open_privacy': setState({ nav: 'settings', settingsSection: 'privacy' }); break;
    case 'open_memory': setState({ nav: 'memory' }); break;
    case 'open_automation': setState({ nav: 'automation' }); break;
    case 'open_automation_settings': void call('open_settings_pane', 'automation'); break;
    case 'open_bluetooth_settings': void call('open_settings_pane', 'bluetooth'); break;
  }
}

export function actionLabel(actionId: string | null | undefined): string | null {
  return ({
    open_mic_settings: 'Open Privacy settings',
    open_models: 'Choose another model',
    open_voice: 'Open Voice settings',
    open_privacy: 'Open Privacy settings',
    open_memory: 'Open Memory',
    open_automation: 'Open Automation',
    open_automation_settings: 'Open Privacy settings',
    open_bluetooth_settings: 'Open Privacy settings',
  } as Record<string, string>)[actionId || ''] ?? null;
}

async function respond(a: Approval, approved: boolean, remember = false) {
  // After Allow the dialog shows "running" and closes only on the tool's real result.
  if (approved) setState(s => ({ approvals: s.approvals.map(x => x.id === a.id ? { ...x, status: 'running' as const, error: undefined } : x) }));
  const r = await call<boolean>('respond_approval', a.id, approved, remember);
  if (!r.ok) toastError(r.error);
  if (!approved || (r.ok && !r.data)) setState(s => ({ approvals: s.approvals.filter(x => x.id !== a.id) }));
}

function ApprovalDialog({ a }: { a: Approval }) {
  if (a.tool === 'remember') {
    return (
      <Dialog open onClose={() => respond(a, false)} size="sm" icon="memory" tone={a.sensitive ? 'warning' : 'neutral'}
        title="Remember this?" busy={a.status === 'running'}
        footer={<>
          <Button variant="secondary" onClick={() => respond(a, false)} disabled={a.status === 'running'} data-autofocus={a.sensitive || undefined}>Don’t save</Button>
          <Button variant="primary" onClick={() => respond(a, true)} loading={a.status === 'running'}>Save memory</Button>
        </>}>
        <p className="app-selectable" style={{ margin: 0, fontWeight: 500 }}>{a.target}</p>
        <p style={{ margin: 'var(--space-3) 0 0', color: 'var(--fg-muted)' }}>{a.explanation}</p>
        {a.warning && (
          <div className="app-banner is-warning" style={{ marginTop: 'var(--space-3)' }}>
            <Icon name="alert" size={14} /><div className="app-banner-body">{a.warning} Save it only if you’re comfortable keeping it on this Mac.</div>
          </div>
        )}
      </Dialog>
    );
  }
  return <ActionDialog a={a} />;
}

/**
 * Built from the design system's Dialog and permission styles, with a third
 * choice: "Always allow" for this app or site. Sensitive actions (buying,
 * sending, deleting, turning Wi-Fi off…) never offer it.
 */
function ActionDialog({ a }: { a: Approval }) {
  const [choice, setChoice] = React.useState<'once' | 'always' | null>(null);
  const running = a.status === 'running';
  const always = a.canRemember && !a.sensitive;
  const allow = (remember: boolean) => { setChoice(remember ? 'always' : 'once'); void respond(a, true, remember); };
  return (
    <Dialog open onClose={() => respond(a, false)} size="sm" busy={running}
      icon={a.sensitive ? 'alert' : 'automation'} tone={a.sensitive ? 'warning' : 'neutral'}
      title="Setshine wants to act on your Mac"
      footer={<>
        <Button variant="secondary" onClick={() => respond(a, false)} disabled={running} data-autofocus={a.sensitive || undefined}>Don’t allow</Button>
        {always && (
          <Button variant="secondary" onClick={() => allow(true)} disabled={running && choice !== 'always'} loading={running && choice === 'always'}>Always allow</Button>
        )}
        <Button variant={a.sensitive ? 'danger' : 'primary'} onClick={() => allow(false)}
          disabled={running && choice === 'always'} loading={running && choice !== 'always'}>
          {a.status === 'failed' ? 'Try again' : a.sensitive ? a.action : always ? 'Allow once' : 'Allow'}
        </Button>
      </>}>
      <dl className="ss-perm">
        <div><dt>Action</dt><dd className="ss-perm-action">{a.action}</dd></div>
        <div><dt>Target</dt><dd className="ss-perm-target app-selectable">{a.target}</dd></div>
      </dl>
      <p className="ss-perm-why">{a.explanation}</p>
      {a.warning && (
        <div className="app-banner is-warning" style={{ marginTop: 'var(--space-3)' }}>
          <Icon name="alert" size={14} /><div className="app-banner-body">{a.warning}</div>
        </div>
      )}
      {a.systemPermission && (
        <div className="ss-perm-sys"><Icon name="lock" size={14} /><span>Needs {a.systemPermission} permission. macOS asks the first time.</span></div>
      )}
      {a.status === 'failed' && a.error && <div className="ss-perm-error" role="alert"><Icon name="x-circle" size={14} />{a.error}</div>}
      {always && (
        <p className="caption perm-always-note">
          <strong>Always allow</strong> stops these questions for {a.rememberLabel || a.target}. Risky steps like buying or
          sending still ask. Undo it in Automation.
        </p>
      )}
    </Dialog>
  );
}

export function Approvals() {
  const approvals = useStore(s => s.approvals);
  const a = approvals[0];
  return a ? <ApprovalDialog key={a.id} a={a} /> : null;
}

export function Toasts() {
  const toasts = useStore(s => s.toasts);
  return (
    <div className="toasts" aria-live="polite">
      {toasts.map(t => {
        const label = t.actionLabel || actionLabel(t.actionId);
        return (
          <div key={t.id} role={t.tone === 'danger' ? 'alert' : undefined}>
            <Toast tone={t.tone} title={t.title} description={t.description} onDismiss={() => dismissToast(t.id)}
              action={t.undo ? <Button size="sm" variant="secondary" onClick={() => { t.undo!(); dismissToast(t.id); }}>Undo</Button>
                : label ? <Button size="sm" variant="secondary" onClick={() => { runAction(t.actionId); dismissToast(t.id); }}>{label}</Button> : undefined} />
          </div>
        );
      })}
    </div>
  );
}

/** A destructive confirmation that closes only after the operation succeeds. */
export function ConfirmDialog({ open, title, description, confirmLabel, onConfirm, onClose, tone = 'danger' }: {
  open: boolean; title: string; description: React.ReactNode; confirmLabel: string;
  onConfirm: () => Promise<boolean>; onClose: () => void; tone?: 'danger' | 'warning' | 'neutral';
}) {
  const [busy, setBusy] = React.useState(false);
  return (
    <Dialog open={open} onClose={() => !busy && onClose()} title={title} description={description} size="sm" busy={busy}
      icon={tone === 'neutral' ? 'info' : 'alert'} tone={tone}
      footer={<>
        <Button variant="secondary" onClick={onClose} disabled={busy} data-autofocus>Cancel</Button>
        <Button variant={tone === 'danger' ? 'danger' : 'primary'} loading={busy}
          onClick={async () => { setBusy(true); const ok = await onConfirm(); setBusy(false); if (ok) onClose(); }}>{confirmLabel}</Button>
      </>} />
  );
}
