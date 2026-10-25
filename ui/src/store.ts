// App state. The backend is the source of truth: this store only mirrors what
// it reports (voice state, levels, messages, models, tool activity) plus local
// view state (navigation, open panels). Nothing here invents status.
import * as React from 'react';
import type { ActivityItem, ModelEntry, NavId, VoiceState } from './ds';
import { call, type BackendEvent, type ErrorPayload } from './api';

export type BackendState =
  | 'idle' | 'listening' | 'transcribing' | 'thinking' | 'awaiting_approval' | 'speaking' | 'interrupted' | 'error';

export interface TurnView {
  id: string;
  turnId: string;
  role: 'user' | 'assistant';
  text: string;
  origin: 'voice' | 'text';
  createdAt: string;
  status: string;
  model?: string | null;
  provider?: string | null;
  /** How the reply was delivered: "warm", "empathetic"… (live turns only). */
  tone?: string | null;
}

export interface Streaming {
  turnId: string;
  text: string;
  state: 'streaming' | 'done' | 'stopped' | 'interrupted';
  speak: boolean;
  tone?: string | null;
}

export interface Approval {
  id: string;
  tool: string;
  action: string;
  target: string;
  explanation: string;
  sensitive: boolean;
  warning?: string | null;
  systemPermission?: string | null;
  canRemember: boolean;
  /** What "Always allow" covers: an app name or a site. */
  rememberLabel?: string | null;
  status: 'idle' | 'running' | 'failed';
  error?: string;
}

export interface Toast {
  id: number;
  tone: 'neutral' | 'success' | 'warning' | 'danger' | 'info';
  title: string;
  description?: string;
  actionId?: string | null;
  actionLabel?: string;
  undo?: () => void;
}

export interface Recent { id: string; title: string; mode: string; updated_at: string; preview?: string | null }

export interface AppState {
  ready: boolean;
  bootError: ErrorPayload | null;
  version: string;
  settings: any;
  voiceState: BackendState;
  detail: string | null;
  micLevel: number;
  playbackLevel: number;
  levels: number[];
  transcript: string;
  micActive: boolean;
  muted: boolean;
  conversationId: string | null;
  conversationTitle: string;
  turns: TurnView[];
  streaming: Streaming | null;
  models: ModelEntry[];
  recents: Recent[];
  activity: ActivityItem[];
  approvals: Approval[];
  toasts: Toast[];
  error: (ErrorPayload & { turnId?: string | null }) | null;
  nav: NavId;
  settingsSection: string;
  contextOpen: boolean;
  sidebarCollapsed: boolean;
  onboarding: boolean;
  memoriesUsed: { id: string; text: string }[];
  draft: string;
}

const initial: AppState = {
  ready: false, bootError: null, version: '', settings: null,
  voiceState: 'idle', detail: null, micLevel: 0, playbackLevel: 0, levels: [], transcript: '',
  micActive: false, muted: false,
  conversationId: null, conversationTitle: 'New conversation', turns: [], streaming: null,
  models: [], recents: [], activity: [], approvals: [], toasts: [], error: null,
  nav: 'voice', settingsSection: 'general', contextOpen: false, sidebarCollapsed: false,
  onboarding: false, memoriesUsed: [], draft: '',
};

let state: AppState = initial;
const subs = new Set<() => void>();

export function getState() { return state; }
export function setState(patch: Partial<AppState> | ((s: AppState) => Partial<AppState>)) {
  const next = typeof patch === 'function' ? patch(state) : patch;
  state = { ...state, ...next };
  for (const fn of subs) fn();
}
export function useStore<T>(select: (s: AppState) => T): T {
  return React.useSyncExternalStore(
    fn => { subs.add(fn); return () => subs.delete(fn); },
    () => select(state),
  );
}

// ───────── toasts

let toastSeq = 0;
export function toast(t: Omit<Toast, 'id'>, ms = 5000) {
  const id = ++toastSeq;
  setState(s => ({ toasts: [...s.toasts.slice(-2), { ...t, id }] }));
  if (ms > 0) window.setTimeout(() => dismissToast(id), ms);
  return id;
}
export function dismissToast(id: number) {
  setState(s => ({ toasts: s.toasts.filter(t => t.id !== id) }));
}
export function toastError(e: ErrorPayload) {
  toast({ tone: 'danger', title: e.title, description: [e.reason, e.action].filter(Boolean).join(' '), actionId: e.actionId }, 8000);
}

// ───────── mapping backend state → design-system VoiceState

export function orbState(s: BackendState): VoiceState {
  if (s === 'awaiting_approval') return 'idle';
  return s;
}

// ───────── backend events

export function applyEvent(e: BackendEvent) {
  const p = e.payload;
  switch (e.type) {
    case 'state':
      setState(s => ({
        voiceState: p.state, detail: p.detail ?? null,
        error: p.state === 'error' ? s.error : (p.state === 'idle' && s.voiceState === 'error' ? null : s.error),
        transcript: p.state === 'thinking' || p.state === 'idle' ? '' : s.transcript,
      }));
      break;
    case 'level':
      setState(s => {
        const v = s.voiceState === 'speaking' ? p.playback : p.mic;
        return { micLevel: p.mic, playbackLevel: p.playback, levels: [...s.levels.slice(-63), v] };
      });
      break;
    case 'mic':
      setState({ micActive: p.active, muted: p.muted });
      break;
    case 'transcript':
      setState({ transcript: p.text || '' });
      break;
    case 'user_message':
      setState(s => ({
        turns: [...s.turns, { id: p.id, turnId: p.turnId, role: 'user', text: p.text, origin: p.origin, createdAt: p.createdAt, status: 'done' }],
        error: null,
      }));
      break;
    case 'turn_started':
      setState({ streaming: { turnId: p.turnId, text: '', state: 'streaming', speak: p.speak }, error: null });
      break;
    case 'assistant_delta':
      setState(s => s.streaming && s.streaming.turnId === p.turnId
        ? { streaming: { ...s.streaming, text: s.streaming.text + p.text } } : {});
      break;
    case 'turn_done': {
      const status = p.status as string;
      setState(s => {
        const text = (p.text ?? s.streaming?.text ?? '').trim();
        const turns = text || status === 'interrupted' || status === 'stopped'
          ? [...s.turns, { id: 'a-' + p.turnId, turnId: p.turnId, role: 'assistant' as const, text, origin: 'text' as const, createdAt: new Date().toISOString(), status, model: p.model, provider: p.provider, tone: p.tone ?? s.streaming?.tone ?? null }]
          : s.turns;
        return { streaming: null, turns: status === 'failed' && !text ? s.turns : turns };
      });
      refreshRecents();
      break;
    }
    case 'tone':
      setState(s => (s.streaming && s.streaming.turnId === p.turnId ? { streaming: { ...s.streaming, tone: p.tone } } : {}));
      break;
    case 'error':
      setState({ error: p as any });
      break;
    case 'notice':
      toast({ tone: p.tone === 'warning' ? 'warning' : 'info', title: p.text, actionId: p.actionId }, 9000);
      break;
    case 'tool_activity':
      setState(s => {
        const item: ActivityItem & { turnId?: string } = { id: p.id, action: p.action, target: p.target ?? undefined, status: p.status, time: p.time, detail: p.detail ?? undefined, turnId: p.turnId ?? undefined };
        const exists = s.activity.some(a => a.id === p.id);
        const activity = exists ? s.activity.map(a => a.id === p.id ? item : a) : [...s.activity, item].slice(-50);
        // The approval dialog stays open while the tool runs and closes on the real result.
        // A failed tool can't be retried from the dialog (the reply has moved on),
        // so failure closes it and is reported as a toast and in the timeline.
        const approvals = s.approvals.flatMap(a => {
          if (a.id !== p.id) return [a];
          if (p.status === 'running') return [{ ...a, status: 'running' as const }];
          if (p.status === 'succeeded' || p.status === 'declined' || p.status === 'failed') return [];
          return [a];
        });
        const wasAsked = s.approvals.some(a => a.id === p.id);
        const toasts = wasAsked && p.status === 'failed'
          ? [...s.toasts.slice(-2), { id: Date.now(), tone: 'danger' as const, title: `${p.action} failed`, description: p.detail || undefined }]
          : s.toasts;
        return { activity, approvals, toasts };
      });
      break;
    case 'approval_request':
      setState(s => ({ approvals: [...s.approvals.filter(a => a.id !== p.id), { ...(p as any), status: 'idle' }] }));
      break;
    case 'approval_closed':
      setState(s => ({ approvals: s.approvals.filter(a => a.id !== p.id || a.status === 'running') }));
      break;
    case 'conversation':
      setState({
        conversationId: p.conversationId, conversationTitle: p.conversationTitle, turns: p.turns,
        streaming: null, error: null, transcript: '', activity: [], memoriesUsed: [],
      });
      break;
    case 'models':
      setState({ models: p.models });
      break;
    case 'memories_used':
      setState({ memoriesUsed: p.memories });
      break;
    case 'settings':
      setState({ settings: p.settings });
      break;
  }
}

export async function refreshRecents() {
  const r = await call<Recent[]>('list_conversations', '');
  if (r.ok) setState({ recents: r.data });
}

export async function refreshModels() {
  const r = await call<ModelEntry[]>('list_models');
  if (r.ok) setState({ models: r.data });
}

export async function updateSettings(patch: Record<string, unknown>): Promise<boolean> {
  const r = await call<any>('update_settings', patch);
  if (r.ok) { setState({ settings: r.data }); return true; }
  toastError(r.error);
  return false;
}
