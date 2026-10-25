import { ActivityTimeline, IconButton, ProviderBadge, StatusIndicator, type ProviderId } from '../ds';
import { call } from '../api';
import { setState, toastError, useStore } from '../store';

const MODE_LABEL: Record<string, string> = { companion: 'Companion', deep: 'Deep Thinking', tutor: 'Tutor', brainstorm: 'Brainstorming', technical: 'Technical' };

export function ContextPanel() {
  const settings = useStore(s => s.settings);
  const models = useStore(s => s.models);
  const turns = useStore(s => s.turns);
  const activity = useStore(s => s.activity);
  const approvals = useStore(s => s.approvals);
  const memories = useStore(s => s.memoriesUsed);
  if (!settings) return null;
  const current = models.find(m => m.id === `${settings.llm.provider}:${settings.llm.model}`);
  const started = turns[0] ? new Date(turns[0].createdAt).toLocaleString([], { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }) : '—';
  return (
    <div className="ctx">
      <div className="ctx-head">
        <span className="heading">Details</span>
        <IconButton icon="x" label="Close details" size="sm" onClick={() => setState({ contextOpen: false })} />
      </div>
      <section className="ctx-sec">
        <div className="ss-eyebrow">Model</div>
        <div className="settings-inline" style={{ justifyContent: 'space-between' }}>
          <span className="body-strong">{settings.llm.model}</span>
          {current && <StatusIndicator status={current.status} />}
        </div>
        <ProviderBadge provider={settings.llm.provider as ProviderId} />
        {current?.capabilities && current.capabilities.length > 0 && (
          <div className="ctx-caps">{current.capabilities.map(c => <span key={c} className="ss-cap">{c}</span>)}</div>
        )}
      </section>
      <section className="ctx-sec">
        <div className="ss-eyebrow">Conversation</div>
        <dl className="ctx-kv">
          <dt>Started</dt><dd>{started}</dd>
          <dt>Mode</dt><dd>{MODE_LABEL[settings.conversation.mode]}</dd>
          <dt>Turns</dt><dd>{turns.filter(t => t.role === 'user').length}</dd>
        </dl>
      </section>
      <section className="ctx-sec">
        <div className="ss-eyebrow">Memories used</div>
        {memories.length === 0 ? <span className="caption" style={{ color: 'var(--fg-muted)' }}>{settings.memory.enabled ? 'None in the last reply.' : 'Memory is off.'}</span>
          : <div className="list">{memories.map(m => (
            <div key={m.id} className="list-row"><div className="list-main"><span className="list-title is-wrap">{m.text}</span></div>
              <IconButton icon="trash" label="Delete this memory" size="sm" onClick={async () => {
                const r = await call('delete_memory', m.id);
                if (r.ok) setState(s => ({ memoriesUsed: s.memoriesUsed.filter(x => x.id !== m.id) })); else toastError(r.error);
              }} /></div>))}</div>}
      </section>
      <section className="ctx-sec">
        <div className="ss-eyebrow">Tool activity</div>
        {activity.length ? <ActivityTimeline compact items={activity.slice(-6)} /> : <span className="caption" style={{ color: 'var(--fg-muted)' }}>No actions in this conversation.</span>}
      </section>
      {approvals.length > 0 && (
        <section className="ctx-sec">
          <div className="ss-eyebrow">Waiting for you</div>
          <ActivityTimeline compact items={approvals.map(a => ({ id: a.id, action: a.action, target: a.target, status: 'awaiting' }))} />
        </section>
      )}
    </div>
  );
}
