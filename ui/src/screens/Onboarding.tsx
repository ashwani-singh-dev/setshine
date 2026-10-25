import * as React from 'react';
import { AudioVisualizer, Button, Icon, Mark, Select, StatusIndicator, Switch, VoiceOrb } from '../ds';
import { call } from '../api';
import { orbState, refreshModels, setState, toastError, updateSettings, useStore } from '../store';
import { statusLine } from './Voice';

const STEPS = ['welcome', 'where', 'model', 'audio', 'privacy', 'try'] as const;
type Step = (typeof STEPS)[number];
const OPTIONAL: Step[] = ['model', 'audio', 'try'];

function Dots({ step }: { step: Step }) {
  const i = STEPS.indexOf(step);
  return (
    <div className="onb-dots" aria-label={`Step ${i + 1} of ${STEPS.length}`}>
      {STEPS.map((s, j) => <span key={s} className={'onb-dot' + (j < i ? ' is-done' : j === i ? ' is-current' : '')} />)}
    </div>
  );
}

function ModelStep({ where }: { where: 'local' | 'cloud' }) {
  const models = useStore(s => s.models);
  const settings = useStore(s => s.settings);
  React.useEffect(() => { void refreshModels(); }, []);
  if (where === 'cloud') {
    return (
      <>
        <h1 className="title">Set up a cloud model</h1>
        <p className="onb-lead">Add a key from OpenAI, Anthropic or Google in Settings › AI Models after setup. Keys are stored in your macOS Keychain. Until then, Setshine uses a model on this Mac if one is installed.</p>
        <Button onClick={() => { void updateSettings({ general: { onboarding_complete: true } }); setState({ onboarding: false, nav: 'settings', settingsSection: 'models' }); }}>Open AI Models now</Button>
      </>
    );
  }
  const local = models.filter(m => (m as any).location === 'local');
  const ollama = local.find(m => m.name === 'Ollama');
  const installed = local.filter(m => m.name !== 'Ollama');
  const selected = `${settings.llm.provider}:${settings.llm.model}`;
  return (
    <>
      <h1 className="title">Choose a model</h1>
      <p className="onb-lead">Setshine runs language models through Ollama, on this Mac.</p>
      {ollama ? (
        <div className="app-banner is-warning"><Icon name="alert" size={16} />
          <div className="app-banner-body"><span className="app-banner-title">Ollama isn’t running.</span>
            <span className="app-banner-desc">{ollama.note} You can finish setup and pick a model later.</span></div>
          <div className="app-banner-actions"><Button onClick={() => refreshModels()}>Check again</Button></div>
        </div>
      ) : installed.length === 0 ? (
        <p className="onb-lead">No models are installed yet. Install one from Settings › AI Models — Setshine shows the download size and asks first.</p>
      ) : (
        <div className="list">
          {installed.map(m => (
            <div key={m.id} className="list-row is-button" role="button" tabIndex={0}
              onClick={async () => { const r = await call<any>('select_model', m.id); if (r.ok) setState({ settings: r.data }); else toastError(r.error); }}>
              <div className="list-main"><span className="list-title">{m.name}</span><span className="list-sub">{[m.resources, m.capabilities?.join(', ')].filter(Boolean).join(' · ')}</span></div>
              {m.id === selected ? <Icon name="check" size={16} /> : <StatusIndicator status={m.status} />}
            </div>
          ))}
        </div>
      )}
    </>
  );
}

function AudioStep() {
  const levels = useStore(s => s.levels);
  const settings = useStore(s => s.settings);
  const [perm, setPerm] = React.useState<string>('unknown');
  const [devices, setDevices] = React.useState<{ inputs: any[]; outputs: any[] } | null>(null);
  const [testing, setTesting] = React.useState(false);
  React.useEffect(() => {
    void call<any>('get_permissions').then(r => r.ok && setPerm(r.data.microphone));
    void call<any>('list_audio_devices').then(r => r.ok && setDevices(r.data));
    return () => { void call('mic_test', false); };
  }, []);
  const opts = (list: any[] = []) => [{ value: '', label: 'System default' }, ...list.map(d => ({ value: d.name, label: d.name }))];
  return (
    <>
      <h1 className="title">Microphone and speaker</h1>
      <p className="onb-lead">Setshine listens only when you ask it to. You can always type instead.</p>
      <div className="app-banner"><Icon name={perm === 'granted' ? 'check-circle' : 'lock'} size={16} />
        <div className="app-banner-body">
          <span className="app-banner-title">Microphone access: {perm === 'granted' ? 'allowed' : perm === 'denied' ? 'not allowed' : 'not decided yet'}</span>
          <span className="app-banner-desc">{perm === 'denied' ? 'Turn it on in System Settings › Privacy & Security › Microphone.' : perm === 'granted' ? 'macOS shows an indicator whenever the mic is in use.' : 'macOS will ask when you test the microphone.'}</span>
        </div>
        {perm === 'denied' && <div className="app-banner-actions"><Button onClick={() => void call('open_settings_pane', 'microphone')}>Open System Settings</Button></div>}
      </div>
      <Select label="Microphone" value={settings.voice.input_device ?? ''} options={opts(devices?.inputs)} onChange={v => void updateSettings({ voice: { input_device: v || null } })} />
      <Select label="Speaker" value={settings.voice.output_device ?? ''} options={opts(devices?.outputs)} onChange={v => void updateSettings({ voice: { output_device: v || null } })} />
      <div className="settings-inline" style={{ justifyContent: 'flex-start' }}>
        <Button onClick={async () => {
          const r = await call('mic_test', !testing);
          if (r.ok) { setTesting(!testing); void call<any>('get_permissions').then(p => p.ok && setPerm(p.data.microphone)); } else toastError(r.error);
        }}>{testing ? 'Stop test' : 'Test microphone'}</Button>
        <div className="settings-viz"><AudioVisualizer levels={testing ? levels : []} bars={28} source="mic" label="Microphone level" /></div>
      </div>
    </>
  );
}

function PrivacyStep({ where }: { where: 'local' | 'cloud' }) {
  const s = useStore(st => st.settings);
  React.useEffect(() => { if (where === 'local') void updateSettings({ privacy: { local_only: true } }); }, [where]);
  return (
    <>
      <h1 className="title">Privacy</h1>
      <p className="onb-lead">Everything is stored on this Mac. Change any of this later in Settings › Privacy.</p>
      <div className="list">
        <div className="list-row"><div className="list-main"><span className="list-title">Long-term memory</span><span className="list-sub">Remember facts you approve, to personalise replies.</span></div>
          <Switch hideLabel label="Long-term memory" checked={s.memory.enabled} onChange={v => void updateSettings({ memory: { enabled: v } })} /></div>
        <div className="list-row"><div className="list-main"><span className="list-title">Keep conversation history</span><span className="list-sub">For {s.privacy.history_retention_days || 'unlimited'} days.</span></div>
          <Switch hideLabel label="Keep conversation history" checked={s.privacy.history_enabled} onChange={v => void updateSettings({ privacy: { history_enabled: v } })} /></div>
        <div className="list-row"><div className="list-main"><span className="list-title">Local-only mode</span><span className="list-sub">Block every cloud model and cloud voice.</span></div>
          <Switch hideLabel label="Local-only mode" checked={s.privacy.local_only} onChange={v => void updateSettings({ privacy: { local_only: v } })} /></div>
      </div>
    </>
  );
}

function TryStep({ onDone }: { onDone: () => void }) {
  const st = useStore(s => s.voiceState);
  const level = useStore(s => (s.voiceState === 'speaking' ? s.playbackLevel : s.micLevel));
  const turns = useStore(s => s.turns);
  const settings = useStore(s => s.settings);
  const [start] = React.useState(() => turns.length);
  const replied = turns.length > start && turns[turns.length - 1].role === 'assistant' && st === 'idle';
  return (
    <div className="onb-try">
      <h1 className="title">Say hello</h1>
      <VoiceOrb state={orbState(st)} level={st === 'listening' || st === 'speaking' ? level : undefined} size={172}
        onClick={() => (st === 'listening' ? call('ptt_release') : call('ptt_press'))} />
      <div className="voice-status caption"><span className={'voice-status-dot is-' + st} />
        <span>{replied ? 'That worked. Setshine heard you and answered.' : statusLine(st, null, { handsFree: settings.voice.talk_mode === 'hands_free', micActive: false, muted: false })}</span></div>
      {replied && <Button variant="primary" onClick={onDone}>Continue to Voice</Button>}
    </div>
  );
}

export function Onboarding() {
  const [step, setStep] = React.useState<Step>('welcome');
  const [where, setWhere] = React.useState<'local' | 'cloud'>('local');
  const i = STEPS.indexOf(step);
  const finish = async () => {
    await call('mic_test', false);
    await updateSettings({ general: { onboarding_complete: true } });
    setState({ onboarding: false, nav: 'voice' });
  };
  const next = () => (i === STEPS.length - 1 ? finish() : setStep(STEPS[i + 1]));
  return (
    <div className="onb">
      <div className="onb-col">
        {step === 'welcome' && (<>
          <Mark size={40} />
          <h1 className="greeting">Setshine is a companion you can talk to.</h1>
          <p className="onb-lead">Speak naturally, interrupt any time, or type. It runs on this Mac by default, and acts on your Mac only through a small set of tools you control.</p>
        </>)}
        {step === 'where' && (<>
          <h1 className="title">Where should Setshine think?</h1>
          <div className="onb-options" role="radiogroup" aria-label="Where Setshine runs">
            <button type="button" role="radio" aria-checked={where === 'local'} className={'onb-option' + (where === 'local' ? ' is-selected' : '')} onClick={() => setWhere('local')}>
              <span className="onb-option-title"><Icon name="device" />On this Mac <span className="onb-tag">Recommended</span></span>
              <span className="onb-option-desc">Free, private, works offline. Needs no account.</span>
            </button>
            <button type="button" role="radio" aria-checked={where === 'cloud'} className={'onb-option' + (where === 'cloud' ? ' is-selected' : '')} onClick={() => setWhere('cloud')}>
              <span className="onb-option-title"><Icon name="cloud" />Cloud</span>
              <span className="onb-option-desc">Uses your own API key. Your messages go to the provider you choose.</span>
            </button>
          </div>
        </>)}
        {step === 'model' && <ModelStep where={where} />}
        {step === 'audio' && <AudioStep />}
        {step === 'privacy' && <PrivacyStep where={where} />}
        {step === 'try' && <TryStep onDone={finish} />}
        <Dots step={step} />
        <div className="onb-foot">
          <Button variant="ghost" onClick={() => setStep(STEPS[Math.max(0, i - 1)])} disabled={i === 0}>Back</Button>
          <div className="onb-foot-right">
            {OPTIONAL.includes(step) && <Button variant="ghost" onClick={next}>Skip</Button>}
            {step !== 'try' && <Button variant="primary" size="lg" onClick={next}>Continue</Button>}
          </div>
        </div>
      </div>
    </div>
  );
}
