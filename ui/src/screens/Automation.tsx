import * as React from 'react';
import {
  ActivityTimeline, Button, EmptyState, Icon, IconButton, Input, Select, SettingsGroup, SettingsRow, Skeleton, Switch,
  type ActivityItem,
} from '../ds';
import { call } from '../api';
import { toastError, updateSettings, useStore } from '../store';

interface ToolInfo { name: string; label: string; description: string; enabled: boolean; available: boolean; confirmation: string | null; alwaysConfirm: boolean; permission: string | null }
interface AppInfo { bundleId: string; name: string; allowed: boolean }
interface BrowserList { browsers: { bundleId: string; name: string; setting: string }[]; default: string | null; selected: string | null }
interface Allowed { key: string; kind: 'app' | 'web'; label: string; detail?: string; legacy?: boolean }

const CONFIRM = [
  { value: 'always', label: 'Always ask' },
  { value: 'sensitive', label: 'Ask for sensitive actions' },
];

export function ToolSettings() {
  const settings = useStore(s => s.settings);
  const [tools, setTools] = React.useState<ToolInfo[] | null>(null);
  const [apps, setApps] = React.useState<AppInfo[] | null>(null);
  const [shortcuts, setShortcuts] = React.useState<string[] | null>(null);
  const [browsers, setBrowsers] = React.useState<BrowserList | null>(null);
  const [domain, setDomain] = React.useState('');
  const [appFilter, setAppFilter] = React.useState('');

  const load = React.useCallback(async () => {
    const [t, a, b] = await Promise.all([call<ToolInfo[]>('get_tools'), call<AppInfo[]>('list_apps'), call<BrowserList>('list_browsers')]);
    if (t.ok) setTools(t.data); else toastError(t.error);
    if (a.ok) setApps(a.data); else toastError(a.error);
    if (b.ok) setBrowsers(b.data);
  }, []);
  React.useEffect(() => { void load(); }, [load, settings?.tools]);

  const allowedApps: string[] = settings?.tools?.allowed_apps ?? [];
  const setApp = async (app: AppInfo, allowed: boolean) => {
    // An empty list means "the built-in safe list"; the first change makes it explicit.
    const current = allowedApps.length ? allowedApps : (apps ?? []).filter(a => a.allowed).map(a => a.bundleId);
    const next = allowed ? [...new Set([...current, app.bundleId])] : current.filter(id => id !== app.bundleId);
    await updateSettings({ tools: { allowed_apps: next } });
  };
  const domains: string[] = settings?.tools?.allowed_url_domains ?? [];
  const alwaysAllow: string[] = settings?.tools?.always_allow ?? [];
  const addDomain = async () => {
    const d = domain.trim().toLowerCase().replace(/^https?:\/\//, '').replace(/\/.*$/, '').replace(/^www\./, '');
    if (!/^([a-z0-9-]+\.)+[a-z]{2,}$/.test(d)) { toastError({ code: 'invalid', title: 'That isn’t a website address.', action: 'Use a form like example.com.' }); return; }
    if (await updateSettings({ tools: { always_allow: [...new Set([...alwaysAllow, `web:${d}`])] } })) setDomain('');
  };
  const appName = (bundleId: string) => apps?.find(a => a.bundleId === bundleId)?.name;
  const allowed: Allowed[] = [
    ...alwaysAllow.map(key => {
      const [kind, value] = [key.slice(0, 3) as 'app' | 'web', key.slice(4)];
      return kind === 'app'
        ? { key, kind, label: appName(value) ?? value, detail: 'opens without asking' }
        : { key, kind, label: value, detail: 'opens and uses this site and its subdomains without asking' };
    }),
    ...domains.filter(d => !alwaysAllow.includes(`web:${d}`)).map(d => ({ key: d, kind: 'web' as const, label: d, detail: 'opens and uses this site and its subdomains without asking', legacy: true })),
  ].sort((x, y) => x.kind.localeCompare(y.kind) || x.label.localeCompare(y.label));
  const removeAllowed = (a: Allowed) => void updateSettings({ tools: a.legacy
    ? { allowed_url_domains: domains.filter(x => x !== a.key) }
    : { always_allow: alwaysAllow.filter(x => x !== a.key) } });
  const chosen = browsers?.browsers.find(b => b.bundleId === (browsers.selected ?? ''))
    ?? browsers?.browsers.find(b => b.name === browsers.default) ?? browsers?.browsers.find(b => b.bundleId === 'com.apple.Safari');
  const approvedShortcuts: string[] = settings?.tools?.allowed_shortcuts ?? [];
  const loadShortcuts = async () => {
    const r = await call<string[]>('list_shortcuts');
    if (r.ok) setShortcuts(r.data); else toastError(r.error);
  };

  if (!tools) return <Skeleton variant="text" lines={6} label="Loading tools" />;
  const filteredApps = (apps ?? []).filter(a => a.name.toLowerCase().includes(appFilter.toLowerCase()));
  return (
    <>
      <SettingsGroup title="Tools" description="Setshine can only act through this fixed list. There’s no free-form shell or script access.">
        {tools.map(t => (
          <SettingsRow key={t.name} title={t.label} description={<>{t.description}{' '}
            <span style={{ color: 'var(--fg-subtle)' }}>{!t.available ? 'Not available on this Mac.' : t.permission ? `Needs ${t.permission} permission.` : 'No macOS permission needed.'}</span></>}>
            <div className="settings-inline">
              {t.confirmation !== null && !t.alwaysConfirm && (
                <Select value={t.confirmation} options={CONFIRM} hideLabel label={`${t.label} confirmation`} width={200} disabled={!t.enabled || !t.available}
                  onChange={v => void updateSettings({ tools: { confirmation: { ...settings.tools.confirmation, [t.name]: v } } })} />
              )}
              {t.alwaysConfirm && <span className="caption" style={{ color: 'var(--fg-muted)' }}>Always asks</span>}
              <Switch checked={t.enabled && t.available} disabled={!t.available} label={t.label} hideLabel
                onChange={v => void updateSettings({ tools: { enabled: { ...settings.tools.enabled, [t.name]: v } } })} />
            </div>
          </SettingsRow>
        ))}
      </SettingsGroup>

      <SettingsGroup title="While Setshine works" description="So you always know when Setshine is acting on your Mac.">
        <SettingsRow title="Show when Setshine is in control"
          description="A soft glow around the screen and a “Setshine is…” bar with a Stop button, while it opens apps, uses your browser or changes settings.">
          <Switch hideLabel label="Show when Setshine is in control" checked={settings.general.show_control_overlay}
            onChange={v => void updateSettings({ general: { show_control_overlay: v } })} />
        </SettingsRow>
      </SettingsGroup>

      {browsers && (
        <SettingsGroup title="Browser" description="Browser control works in the browser you already use, with your sign-ins. It acts on the tab in front.">
          <SettingsRow title="Browser to control" htmlFor="browser-pick">
            <Select id="browser-pick" hideLabel label="Browser to control" width={240} value={browsers.selected ?? ''}
              options={[{ value: '', label: `Default browser${browsers.default ? ` (${browsers.default})` : ''}` },
                ...browsers.browsers.map(b => ({ value: b.bundleId, label: b.name }))]}
              onChange={v => void updateSettings({ tools: { browser: v || null } })} />
          </SettingsRow>
          {chosen && (
            <SettingsRow title="One-time setup" stacked description={<>
              {chosen.setting} The first time, macOS also asks whether Setshine may control {chosen.name}. Choose OK.
            </>}>
              <Button size="sm" variant="secondary" onClick={() => void call('open_settings_pane', 'automation')}>Open Automation privacy settings</Button>
            </SettingsRow>
          )}
        </SettingsGroup>
      )}

      <SettingsGroup title="Allowed apps" description="Setshine can open only these apps, and only when you ask. Apps are read from your Applications folders.">
        <SettingsRow title="Find an app" stacked>
          <Input icon="search" placeholder="Filter apps" value={appFilter} onChange={e => setAppFilter(e.target.value)} aria-label="Filter apps" />
        </SettingsRow>
        {apps === null ? <SettingsRow title="Loading apps…" /> : filteredApps.slice(0, 80).map(a => (
          <SettingsRow key={a.bundleId} title={a.name} description={<span className="settings-kv">{a.bundleId}</span>}>
            <Switch checked={a.allowed} label={`Allow ${a.name}`} hideLabel onChange={v => void setApp(a, v)} />
          </SettingsRow>
        ))}
      </SettingsGroup>

      <SettingsGroup title="Always allowed" description="Setshine doesn’t ask before opening these apps or using these websites. Risky steps — buying, sending, deleting, signing in, turning things off — still ask every time.">
        {allowed.length === 0 && (
          <SettingsRow title="Nothing yet" description="Choose Always allow when Setshine asks to open an app or use a website, or add a website here." />
        )}
        {allowed.map(a => (
          <SettingsRow key={a.key} title={a.label} description={`${a.kind === 'app' ? 'App' : 'Website'} · ${a.detail}`}>
            <IconButton icon="trash" label={`Remove ${a.label}`} size="sm" onClick={() => removeAllowed(a)} />
          </SettingsRow>
        ))}
        <SettingsRow title="Add a website" stacked>
          <div className="list-edit">
            <Input placeholder="example.com" value={domain} onChange={e => setDomain(e.target.value)} aria-label="Website"
              onKeyDown={e => { if (e.key === 'Enter') void addDomain(); }} />
            <Button icon="plus" onClick={addDomain} disabled={!domain.trim()}>Add</Button>
          </div>
        </SettingsRow>
      </SettingsGroup>

      <SettingsGroup title="Shortcuts" description="Approve Shortcuts by name. Running one always asks first, because a Shortcut can do anything it was built to do.">
        {shortcuts === null ? (
          <SettingsRow title="Your Shortcuts" description={approvedShortcuts.length ? `${approvedShortcuts.length} approved` : 'None approved'}>
            <Button onClick={loadShortcuts}>Show my Shortcuts</Button>
          </SettingsRow>
        ) : shortcuts.length === 0 ? <SettingsRow title="No Shortcuts found" /> : shortcuts.map(name => (
          <SettingsRow key={name} title={name}>
            <Switch checked={approvedShortcuts.includes(name)} label={`Approve ${name}`} hideLabel
              onChange={v => void updateSettings({ tools: { allowed_shortcuts: v ? [...approvedShortcuts, name] : approvedShortcuts.filter(x => x !== name) } })} />
          </SettingsRow>
        ))}
      </SettingsGroup>
    </>
  );
}

export function AutomationScreen() {
  const approvals = useStore(s => s.approvals);
  const live = useStore(s => s.activity);
  const [audit, setAudit] = React.useState<ActivityItem[] | null>(null);
  React.useEffect(() => {
    void call<ActivityItem[]>('list_tool_activity').then(r => { if (r.ok) setAudit(r.data); });
  }, [live.length]);
  const pending: ActivityItem[] = approvals.map(a => ({ id: a.id, action: a.action, target: a.target, status: 'awaiting' }));
  return (
    <div className="page">
      <div className="page-inner">
        <h1 className="title">Automation</h1>
        <p className="page-sub">What Setshine may do on your Mac, and what it has done.</p>
        {pending.length > 0 && (
          <section className="page-group">
            <div className="ss-eyebrow">Waiting for you</div>
            <ActivityTimeline items={pending} onReview={() => { /* the dialog is already open */ }} />
          </section>
        )}
        <ToolSettings />
        <section className="page-group">
          <div className="ss-eyebrow">Recent activity</div>
          {audit === null ? <Skeleton variant="text" lines={3} /> : audit.length === 0
            ? <EmptyState icon="activity" title="No actions yet" description="Ask Setshine to open an app, check the time or set the volume." />
            : <ActivityTimeline items={audit} />}
          <p className="caption" style={{ color: 'var(--fg-subtle)', margin: 0 }}>
            <Icon name="lock" size={12} /> The log keeps the tool, target and result — never what you said.
          </p>
        </section>
      </div>
    </div>
  );
}
