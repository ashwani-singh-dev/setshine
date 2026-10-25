import * as React from 'react';
import {
  ActivityTimeline, Button, Composer, Icon, IconButton, MessageBubble, ModeSelector, StreamingMessage, VoiceOrb,
  PROVIDERS, type ActivityItem, type ProviderId,
} from '../ds';
import { call } from '../api';
import { Markdown } from '../components/Markdown';
import { useNarrow } from '../hooks';
import { actionLabel, runAction } from '../components/Overlays';
import { orbState, setState, toastError, updateSettings, useStore, type BackendState, type TurnView } from '../store';

function greeting(now = new Date()): string {
  const h = now.getHours();
  const part = h < 5 ? 'Hello' : h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening';
  return `${part}. What’s on your mind?`;
}

function time(iso: string): string {
  const d = new Date(iso);
  return isNaN(d.getTime()) ? '' : d.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
}

export interface StatusOptions { handsFree: boolean; micActive: boolean; muted: boolean; interruptBySpeech?: boolean }

export function statusLine(s: BackendState, detail: string | null, opts: StatusOptions): string {
  switch (s) {
    case 'idle':
      if (opts.muted) return 'Microphone muted.';
      if (detail && /catch/.test(detail)) return 'I didn’t catch that. Try again.';
      if (opts.handsFree && opts.micActive) return 'Listening for your voice. Just start talking.';
      return 'Hold ⌥Space or tap the sun to talk.';
    case 'listening': return opts.handsFree ? 'Listening…' : 'Listening… release to send';
    case 'transcribing': return 'Transcribing…';
    case 'thinking': return 'Thinking…';
    case 'awaiting_approval': return 'Waiting for your approval';
    case 'speaking':
      // Only promise voice interruption when the microphone is actually listening.
      return opts.handsFree && opts.interruptBySpeech !== false
        ? 'Speaking · talk any time to interrupt'
        : 'Speaking · press ⌥Space or Esc to interrupt';
    case 'interrupted': return 'Interrupted — go ahead';
    case 'error': return detail || 'Something went wrong.';
  }
}

/** Hold to talk, or tap once to start and again to send. */
function usePushToTalk() {
  const listening = useStore(s => s.voiceState === 'listening');
  const handsFree = useStore(s => s.settings?.voice?.talk_mode === 'hands_free');
  const pressedAt = React.useRef<number | null>(null);
  const latched = React.useRef(false);
  const down = React.useCallback(() => {
    if (handsFree) return;
    if (latched.current) { latched.current = false; void call('ptt_release'); return; }
    pressedAt.current = performance.now();
    void call('ptt_press');
  }, [handsFree]);
  const up = React.useCallback(() => {
    if (handsFree || pressedAt.current === null) return;
    const held = performance.now() - pressedAt.current;
    pressedAt.current = null;
    if (held > 350) void call('ptt_release');
    else latched.current = true; // a tap: keep listening until the next tap
  }, [handsFree]);
  React.useEffect(() => { if (!listening) latched.current = false; }, [listening]);
  return { down, up };
}

function Turn({ t, last, onRetry }: { t: TurnView; last: boolean; onRetry?: () => void }) {
  if (t.role === 'user') {
    return <MessageBubble role="user" time={time(t.createdAt)} spoken={t.origin === 'voice'}>{t.text}</MessageBubble>;
  }
  if (t.status === 'interrupted' || t.status === 'stopped') {
    return <StreamingMessage text={t.text} state={t.status} />;
  }
  return (
    <MessageBubble role="assistant" time={time(t.createdAt)} copyText={t.text} onRetry={last ? onRetry : undefined}>
      <Markdown text={t.text} />
      {t.status === 'truncated' && <div className="ss-stream-cut"><Icon name="info" size={12} />The reply reached its length limit.</div>}
      {t.tone && <div className="msg-tone" title="The tone Setshine chose for this reply">{t.tone[0].toUpperCase() + t.tone.slice(1)}</div>}
    </MessageBubble>
  );
}

export function VoiceScreen() {
  const st = useStore(s => s.voiceState);
  const detail = useStore(s => s.detail);
  const level = useStore(s => (s.voiceState === 'speaking' ? s.playbackLevel : s.micLevel));
  const transcript = useStore(s => s.transcript);
  const turns = useStore(s => s.turns);
  const streaming = useStore(s => s.streaming);
  const activity = useStore(s => s.activity);
  const error = useStore(s => s.error);
  const settings = useStore(s => s.settings);
  const models = useStore(s => s.models);
  const micActive = useStore(s => s.micActive);
  const muted = useStore(s => s.muted);
  const draft = useStore(s => s.draft);
  const setDraft = (v: string) => setState({ draft: v });
  const ptt = usePushToTalk();
  const handsFree = settings?.voice?.talk_mode === 'hands_free';
  const mode = settings?.conversation?.mode ?? 'companion';
  const conversation = turns.length > 0 || !!streaming;
  const live = st === 'listening' || st === 'speaking';
  const orb = orbState(st);
  const interruptBySpeech = settings?.voice?.interruption !== 'key_only';
  const status = statusLine(st, error?.title ?? detail, { handsFree, micActive, muted, interruptBySpeech });
  const narrow = useNarrow(900);
  const busy = !!streaming || st === 'thinking' || st === 'transcribing' || st === 'awaiting_approval';

  const current = models.find(m => m.id === `${settings?.llm?.provider}:${settings?.llm?.model}`);
  const cloud = current && PROVIDERS[current.provider as ProviderId]?.location === 'cloud';
  const cloudName = cloud ? PROVIDERS[current!.provider as ProviderId].name : null;

  // Stick to the bottom while streaming unless the user scrolled up.
  const scroller = React.useRef<HTMLDivElement>(null);
  const [pinned, setPinned] = React.useState(true);
  React.useEffect(() => {
    const el = scroller.current;
    if (el && pinned) el.scrollTop = el.scrollHeight;
  }, [turns, streaming?.text, activity, pinned]);
  const onScroll = () => {
    const el = scroller.current;
    if (el) setPinned(el.scrollHeight - el.scrollTop - el.clientHeight < 48);
  };

  const send = async (text: string) => {
    const r = await call('send_text', text);
    if (r.ok) setDraft(''); else toastError(r.error);
  };
  const stop = () => void call('stop');
  const changeMode = (id: string) => void updateSettings({ conversation: { mode: id } });
  const retry = () => void call('retry');
  const micToggle = () => {
    if (handsFree) void call('set_muted', !muted);
    else if (st === 'listening') void call('ptt_release');
    else void call('ptt_press');
  };
  const composerMic: 'off' | 'listening' | 'muted' | 'unavailable' =
    error?.code === 'microphone_permission_denied' ? 'unavailable'
      : muted ? 'muted' : st === 'listening' || (handsFree && micActive) ? 'listening' : 'off';

  const stopButton = st === 'speaking'
    ? <Button variant="secondary" icon="stop" onClick={stop}>Stop speaking</Button>
    : st === 'thinking' || st === 'transcribing'
      ? <Button variant="secondary" icon="x" onClick={stop}>Cancel</Button>
      : null;
  const recovery = st === 'error' && error?.actionId
    ? <Button variant="secondary" onClick={() => runAction(error.actionId)}>{actionLabel(error.actionId) || error.action}</Button>
    : null;

  const micButton = (
    <IconButton className={'voice-mic' + (st === 'listening' ? ' is-active' : '')} icon={handsFree && muted ? 'mic-off' : 'mic'}
      label={handsFree ? (muted ? 'Unmute microphone' : 'Mute microphone') : st === 'listening' ? 'Stop listening and send' : 'Hold to talk'}
      variant="secondary" size="lg" active={st === 'listening'} tooltip shortcut="⌥Space"
      onPointerDown={e => { e.preventDefault(); handsFree ? micToggle() : ptt.down(); }}
      onPointerUp={ptt.up} onPointerLeave={ptt.up}
      onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); micToggle(); } }} />
  );

  const dot = <span className={'voice-status-dot is-' + st} aria-hidden="true" />;
  const errorBanner = st === 'error' && error && (
    <div className="app-banner is-danger" role="alert">
      <Icon name="alert" size={16} />
      <div className="app-banner-body">
        <span className="app-banner-title">{error.title}</span>
        {(error.reason || error.action) && <span className="app-banner-desc">{[error.reason, !error.actionId && error.action].filter(Boolean).join(' ')}</span>}
      </div>
      {recovery && <div className="app-banner-actions">{recovery}</div>}
    </div>
  );

  // Tool runs appear between turns, after the user message that started them.
  const byTurn = React.useMemo(() => {
    const map = new Map<string, ActivityItem[]>();
    for (const a of activity as Array<ActivityItem & { turnId?: string }>) {
      const k = a.turnId || '';
      map.set(k, [...(map.get(k) || []), a]);
    }
    return map;
  }, [activity]);
  const lastAssistant = [...turns].reverse().find(t => t.role === 'assistant');

  return (
    <div className="voice">
      {!conversation && <div className="voice-wash" aria-hidden="true" />}
      {!conversation ? (
        <div className="voice-center">
          <h1 className="voice-greeting greeting">{greeting()}</h1>
          <VoiceOrb state={orb} level={live ? level : undefined} size={172}
            onClick={handsFree ? undefined : () => (st === 'listening' ? call('ptt_release') : call('ptt_press'))} />
          <div className="voice-status caption" aria-live="polite">{dot}<span>{status}</span></div>
          {st === 'listening' && <p className="voice-transcript body-long">{transcript || ' '}</p>}
          {errorBanner}
          <div className="voice-controls">{micButton}{stopButton}</div>
        </div>
      ) : (
        <div className="voice-turns" ref={scroller} onScroll={onScroll}>
          <div className="voice-turns-inner">
            {turns.map((t, i) => (
              <React.Fragment key={t.id + i}>
                <Turn t={t} last={t === lastAssistant && !streaming} onRetry={retry} />
                {t.role === 'user' && byTurn.get(t.turnId) && <ActivityTimeline compact items={byTurn.get(t.turnId)!} />}
              </React.Fragment>
            ))}
            {streaming && (
              <StreamingMessage text={streaming.text || ' '} state={streaming.state}
                speaking={streaming.speak && st === 'speaking'} onStop={stop} />
            )}
            {errorBanner}
          </div>
        </div>
      )}
      <div className="voice-dock">
        <div className="voice-dock-inner">
          {conversation && !pinned && (
            <Button className="voice-jump" variant="ghost" size="sm" icon="chevron-down"
              onClick={() => { setPinned(true); const el = scroller.current; if (el) el.scrollTop = el.scrollHeight; }}>Jump to latest</Button>
          )}
          {conversation && (
            <div className="voice-dock-status">
              <VoiceOrb state={orb} level={live ? level : undefined} size={72}
                onClick={handsFree ? undefined : () => (st === 'listening' ? call('ptt_release') : call('ptt_press'))} />
              <div className="voice-status caption" aria-live="polite">{dot}<span>{st === 'listening' && transcript ? transcript : status}</span></div>
              {stopButton}
              {micButton}
            </div>
          )}
          {!narrow && <ModeSelector value={mode} onChange={changeMode} hideDescription={conversation} />}
          <Composer value={draft} onChange={setDraft} onSubmit={send} busy={busy} onStop={stop}
            mic={composerMic} onMicToggle={micToggle}
            toolbar={narrow ? <ModeSelector compact hideDescription value={mode} onChange={changeMode} /> : undefined}
            placeholder={cloudName ? `Message Setshine — sent to ${cloudName}` : 'Message Setshine…'} />
          {cloudName && (
            <span className="voice-cloud-note caption"><Icon name="cloud" size={12} />Messages in this conversation are sent to {cloudName}.</span>
          )}
        </div>
      </div>
    </div>
  );
}
