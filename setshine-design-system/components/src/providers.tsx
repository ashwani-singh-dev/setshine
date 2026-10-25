import * as React from 'react';
import { Icon } from './icons';
import { cx, Button, Popover, StatusIndicator, Status } from './primitives';

export type ProviderId = 'ollama' | 'mlx' | 'openai' | 'anthropic' | 'gemini';
export const PROVIDERS: Record<ProviderId, { name: string; location: 'local' | 'cloud' }> = {
  ollama: { name: 'Ollama', location: 'local' },
  mlx: { name: 'Apple MLX', location: 'local' },
  openai: { name: 'OpenAI', location: 'cloud' },
  anthropic: { name: 'Anthropic', location: 'cloud' },
  gemini: { name: 'Google Gemini', location: 'cloud' },
};

/* ───────── ProviderBadge ───────── */
export interface ProviderBadgeProps {
  provider: ProviderId;
  /** Hide the provider name: show only On this Mac / Cloud. */
  locationOnly?: boolean;
  /** The entry comes from UI fixtures, not a real provider — always shown, never hidden. */
  fixture?: boolean;
}
/** Where a model runs, in words: "On this Mac" (neutral) or "Cloud" (tide, data leaves the device). */
export function ProviderBadge({ provider, locationOnly, fixture }: ProviderBadgeProps) {
  const p = PROVIDERS[provider];
  const cloud = p.location === 'cloud';
  return (
    <span className="ss-pbadge-wrap">
      <span className={cx('ss-pbadge', cloud ? 'is-cloud' : 'is-local')} title={cloud ? 'Messages are sent to ' + p.name : 'Runs on this Mac'}>
        <Icon name={cloud ? 'cloud' : 'device'} size={12} />
        {!locationOnly && <span className="ss-pbadge-name">{p.name}</span>}
        <span className="ss-pbadge-loc">{cloud ? 'Cloud' : 'On this Mac'}</span>
      </span>
      {fixture && <span className="ss-fixture" title="Sample data for UI development — not a real provider connection">Fixture</span>}
    </span>
  );
}

/* ───────── ModelSelector ───────── */
export interface ModelEntry {
  id: string;
  provider: ProviderId;
  /** "Llama 3.2 3B" */
  name: string;
  status: Status;
  /** Short capability words: "Voice", "Tools", "Vision", "128K context". */
  capabilities?: string[];
  /** "2.0 GB · ~4 GB memory" — only when known. */
  resources?: string;
  /** Short status reason: "Add an API key", "ollama pull llama3.2". */
  note?: string;
  /** Sample entry from UI fixtures. */
  fixture?: boolean;
}
export interface ModelSelectorProps {
  models: ModelEntry[];
  value?: string;
  onChange: (id: string) => void;
  /** Set up a not-configured / not-installed entry: open credentials, or ask before a download. */
  onConfigure?: (id: string) => void;
  /** Opens Settings › AI Models. */
  onManage?: () => void;
  align?: 'start' | 'end';
  side?: 'top' | 'bottom';
}
export function ModelSelector({ models, value, onChange, onConfigure, onManage, align = 'start', side = 'bottom' }: ModelSelectorProps) {
  const current = models.find(m => m.id === value);
  const local = models.filter(m => PROVIDERS[m.provider].location === 'local');
  const cloud = models.filter(m => PROVIDERS[m.provider].location === 'cloud');
  const isCloud = current && PROVIDERS[current.provider].location === 'cloud';
  const trigger = (
    <button type="button" className={cx('ss-model-trigger', isCloud && 'is-cloud')} aria-label={'Model: ' + (current ? current.name : 'none selected')}>
      <Icon name={current ? (isCloud ? 'cloud' : 'device') : 'alert'} size={14} />
      <span className="ss-model-trigger-name">{current ? current.name : 'Choose a model'}</span>
      {current && current.status !== 'available' && <StatusIndicator status={current.status} compact />}
      {current?.fixture && <span className="ss-fixture">Fixture</span>}
      <Icon name="chevron-down" size={12} />
    </button>
  );
  return (
    <Popover trigger={trigger} label="Choose a model" align={align} side={side} width={360}>
      {close => {
        const row = (m: ModelEntry) => {
          const selectable = m.status === 'available';
          const setup = m.status === 'not-configured' || m.status === 'not-installed';
          return (
            <li key={m.id} className={cx('ss-model-row', m.id === value && 'is-selected', !selectable && 'is-unselectable')}>
              <button type="button" className="ss-model-pick" disabled={!selectable} aria-current={m.id === value || undefined}
                onClick={() => { onChange(m.id); close(); }}>
                <span className="ss-model-main">
                  <span className="ss-model-name">{m.name}{m.fixture && <span className="ss-fixture">Fixture</span>}</span>
                  <span className="ss-model-meta">{PROVIDERS[m.provider].name}{m.resources && <> · {m.resources}</>}</span>
                  {m.capabilities && m.capabilities.length > 0 && <span className="ss-model-caps">{m.capabilities.map(c => <span key={c} className="ss-cap">{c}</span>)}</span>}
                </span>
                <span className="ss-model-side">
                  {m.id === value ? <Icon name="check" size={14} className="ss-model-check" /> : <StatusIndicator status={m.status} />}
                  {m.note && <span className="ss-model-note">{m.note}</span>}
                </span>
              </button>
              {setup && onConfigure && <Button size="sm" variant="secondary" onClick={() => { onConfigure(m.id); close(); }}>{m.status === 'not-installed' ? 'Install…' : 'Set up'}</Button>}
            </li>
          );
        };
        return (
          <div className="ss-model-panel">
            {local.length > 0 && <section><h4 className="ss-model-group"><Icon name="device" size={12} />On this Mac</h4><ul>{local.map(row)}</ul></section>}
            {cloud.length > 0 && (
              <section>
                <h4 className="ss-model-group is-cloud"><Icon name="cloud" size={12} />Cloud</h4>
                <p className="ss-model-cloudnote">Conversations with these models are sent to the provider's servers.</p>
                <ul>{cloud.map(row)}</ul>
              </section>
            )}
            {onManage && <div className="ss-model-foot"><Button variant="ghost" size="sm" icon="settings" onClick={() => { onManage(); close(); }}>Manage models…</Button></div>}
          </div>
        );
      }}
    </Popover>
  );
}
