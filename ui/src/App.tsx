import * as React from 'react';
import { AppShell, Button, ErrorState, IconButton, ModelSelector, Sidebar, Skeleton, type NavId } from './ds';
import { backendReady, call, hasBackend, onBackendEvent } from './api';
import { Approvals, Toasts } from './components/Overlays';
import { useNarrow } from './hooks';
import { applyEvent, getState, refreshModels, refreshRecents, setState, toastError, useStore } from './store';
import { AutomationScreen } from './screens/Automation';
import { ContextPanel } from './screens/ContextPanel';
import { ExploreScreen } from './screens/Explore';
import { HistoryScreen } from './screens/History';
import { MemoryScreen } from './screens/Memory';
import { Onboarding } from './screens/Onboarding';
import { SettingsScreen } from './screens/Settings';
import { VoiceScreen } from './screens/Voice';

const NAV_ORDER: NavId[] = ['voice', 'history', 'explore', 'memory', 'automation'];

async function boot() {
  await backendReady();
  const r = await call<any>('bootstrap');
  if (!r.ok) { setState({ bootError: r.error }); return; }
  const b = r.data;
  setState({
    ready: true, version: b.version, settings: b.settings, models: b.models, recents: b.recents,
    voiceState: b.assistant.state, conversationId: b.assistant.conversationId, conversationTitle: b.assistant.conversationTitle,
    turns: b.assistant.turns, micActive: b.assistant.micActive, muted: b.assistant.muted,
    onboarding: !b.settings.general.onboarding_complete,
  });
}

function relativeWhen(iso: string): string {
  const ms = Date.now() - new Date(iso).getTime();
  const m = Math.round(ms / 60000);
  if (m < 60) return `${Math.max(1, m)}m`;
  const h = Math.round(m / 60);
  if (h < 24) return `${h}h`;
  return new Date(iso).toLocaleDateString([], { weekday: 'short' });
}

function useTheme() {
  const theme = useStore(s => s.settings?.general?.theme ?? 'system');
  React.useEffect(() => {
    const mq = window.matchMedia('(prefers-color-scheme: light)');
    const apply = () => {
      const t = theme === 'system' ? (mq.matches ? 'light' : 'dark') : theme;
      document.documentElement.setAttribute('data-theme', t);
    };
    apply();
    mq.addEventListener('change', apply);
    return () => mq.removeEventListener('change', apply);
  }, [theme]);
}

function useShortcuts() {
  React.useEffect(() => {
    let pttDown = false;
    const down = (e: KeyboardEvent) => {
      const s = getState();
      if (e.altKey && e.code === 'Space') {
        e.preventDefault();
        // Push-to-talk listens while held; in hands-free mode the press interrupts.
        if (!e.repeat && !pttDown) { pttDown = true; void call('ptt_press'); }
        return;
      }
      if (e.key === 'Escape') {
        if (s.voiceState !== 'idle' || s.streaming) { e.preventDefault(); void call('stop'); return; }
        if (s.contextOpen) setState({ contextOpen: false });
        return;
      }
      if (!e.metaKey) return;
      if (e.key === 'n' || e.key === 'N') { e.preventDefault(); void call('new_conversation').then(() => setState({ nav: 'voice' })); }
      else if (e.key === ',') { e.preventDefault(); setState({ nav: 'settings' }); }
      else if (e.key === '\\') { e.preventDefault(); setState({ sidebarCollapsed: !s.sidebarCollapsed }); }
      else if (/^[1-5]$/.test(e.key)) { e.preventDefault(); setState({ nav: NAV_ORDER[Number(e.key) - 1] }); }
    };
    const up = (e: KeyboardEvent) => {
      if (pttDown && (e.code === 'Space' || e.key === 'Alt')) { pttDown = false; void call('ptt_release'); }
    };
    const blur = () => { if (pttDown) { pttDown = false; void call('ptt_release'); } };
    window.addEventListener('keydown', down);
    window.addEventListener('keyup', up);
    window.addEventListener('blur', blur);
    return () => { window.removeEventListener('keydown', down); window.removeEventListener('keyup', up); window.removeEventListener('blur', blur); };
  }, []);
}

// The titlebar areas the design system marks as drag regions move the native window.
function useWindowDrag() {
  React.useEffect(() => {
    const isBar = (el: EventTarget | null) => el instanceof HTMLElement
      && (el.classList.contains('ss-shell-bar') || el.classList.contains('ss-sidebar-top') || el.classList.contains('app-dragbar') || el.classList.contains('app-toolbar-spacer'));
    const onDown = (e: MouseEvent) => { if (e.button === 0 && isBar(e.target)) { e.preventDefault(); void call('window_drag'); } };
    const onDbl = (e: MouseEvent) => { if (isBar(e.target)) void call('window_zoom'); };
    document.addEventListener('mousedown', onDown);
    document.addEventListener('dblclick', onDbl);
    return () => { document.removeEventListener('mousedown', onDown); document.removeEventListener('dblclick', onDbl); };
  }, []);
}

export function App() {
  const ready = useStore(s => s.ready);
  const bootError = useStore(s => s.bootError);
  const nav = useStore(s => s.nav);
  const onboarding = useStore(s => s.onboarding);
  const settings = useStore(s => s.settings);
  const models = useStore(s => s.models);
  const recents = useStore(s => s.recents);
  const conversationId = useStore(s => s.conversationId);
  const contextOpen = useStore(s => s.contextOpen);
  const collapsedPref = useStore(s => s.sidebarCollapsed);
  const approvals = useStore(s => s.approvals);
  const narrow = useNarrow(900);
  const veryNarrow = useNarrow(1200);
  useTheme();
  useShortcuts();
  useWindowDrag();

  React.useEffect(() => {
    const off = onBackendEvent(e => {
      if (e.type === 'model_pull') window.dispatchEvent(new CustomEvent('setshine:pull', { detail: e.payload }));
      else applyEvent(e);
    });
    void boot();
    const t = window.setInterval(() => { if (getState().ready) void refreshModels(); }, 30_000);
    return () => { off(); window.clearInterval(t); };
  }, []);

  if (!hasBackend() && !ready && !bootError) {
    // Opened outside the app (e.g. `vite dev`): say so instead of faking data.
    window.setTimeout(() => { if (!hasBackend()) setState({ bootError: { code: 'no_backend', title: 'Setshine’s engine isn’t connected.', reason: 'This page is the app’s interface and needs the Setshine app around it.', action: 'Start Setshine with `uv run setshine`.' } }); }, 1500);
  }
  if (bootError) {
    return (
      <div className="onb"><div className="onb-col">
        <ErrorState layout="panel" title={bootError.title} description={[bootError.reason, bootError.action].filter(Boolean).join(' ')}
          action={<Button icon="retry" onClick={() => { setState({ bootError: null }); void boot(); }}>Try again</Button>} />
      </div></div>
    );
  }
  if (!ready || !settings) {
    return <div className="onb"><div className="onb-col"><Skeleton variant="text" lines={3} label="Starting Setshine" /></div></div>;
  }
  if (onboarding) {
    return (<>
      <div className="app-dragbar" style={{ height: 'var(--titlebar)' }} />
      <Onboarding />
      <Approvals /><Toasts />
    </>);
  }

  const collapsed = collapsedPref || narrow || (contextOpen && veryNarrow);
  const selected = `${settings.llm.provider}:${settings.llm.model}`;
  const toolbar = (<>
    <div className="app-toolbar-spacer" style={{ flex: 1, alignSelf: 'stretch' }} />
    <ModelSelector models={models} value={selected} align="end"
      onChange={async id => { const r = await call<any>('select_model', id); if (r.ok) { setState({ settings: r.data }); void refreshModels(); } else toastError(r.error); }}
      onConfigure={() => setState({ nav: 'settings', settingsSection: 'models' })}
      onManage={() => setState({ nav: 'settings', settingsSection: 'models' })} />
    <IconButton icon="sidebar" label={contextOpen ? 'Hide details' : 'Show details'} tooltip active={contextOpen}
      onClick={() => setState({ contextOpen: !contextOpen })} style={{ transform: 'scaleX(-1)' }} />
  </>);

  return (
    <>
      <AppShell
        sidebarCollapsed={collapsed}
        sidebar={<Sidebar active={nav} onNavigate={id => setState({ nav: id })}
          onNewConversation={() => void call('new_conversation').then(() => { setState({ nav: 'voice' }); void refreshRecents(); })}
          collapsed={collapsed} onToggleCollapsed={narrow ? undefined : () => setState({ sidebarCollapsed: !collapsedPref })}
          recents={recents.slice(0, 8).map(r => ({ id: r.id, title: r.title, when: relativeWhen(r.updated_at) }))}
          activeConversation={conversationId ?? undefined}
          onOpenConversation={id => void call('open_conversation', id).then(r => r.ok ? setState({ nav: 'voice' }) : toastError(r.error))}
          pendingApprovals={approvals.length} />}
        toolbar={toolbar}
        contextPanel={<ContextPanel />}
        contextOpen={contextOpen}
      >
        {nav === 'voice' && <VoiceScreen />}
        {nav === 'history' && <HistoryScreen />}
        {nav === 'explore' && <ExploreScreen />}
        {nav === 'memory' && <MemoryScreen />}
        {nav === 'automation' && <AutomationScreen />}
        {nav === 'settings' && <SettingsScreen />}
      </AppShell>
      <Approvals />
      <Toasts />
    </>
  );
}
