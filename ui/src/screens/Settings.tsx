import * as React from 'react';
import {
  AudioVisualizer, Button, Dialog, Icon, Input, ProviderBadge, Select, SettingsGroup, SettingsRow, StatusIndicator,
  Switch, type IconName, type SelectOption, type Status,
} from '../ds';
import { call } from '../api';
import { ConfirmDialog } from '../components/Overlays';
import { refreshModels, setState, toast, toastError, updateSettings, useStore } from '../store';
import { ToolSettings } from './Automation';

const SECTIONS: { id: string; label: string; icon: IconName }[] = [
  { id: 'general', label: 'General', icon: 'settings' },
  { id: 'models', label: 'AI Models', icon: 'device' },
  { id: 'voice', label: 'Voice', icon: 'voice' },
  { id: 'privacy', label: 'Privacy', icon: 'lock' },
  { id: 'automation', label: 'Automation', icon: 'automation' },
  { id: 'diagnostics', label: 'Diagnostics', icon: 'activity' },
];

const gb = (bytes?: number | null) => (bytes ? `${(bytes / 1e9).toFixed(1)} GB` : '');
const mb = (bytes: number) => `${Math.round(bytes / 1e6)} MB`;

// ───────────────────────────────────────────── General

function General() {
  const s = useStore(st => st.settings);
  const version = useStore(st => st.version);
  return (
    <>
      <SettingsGroup title="Appearance">
        <SettingsRow title="Theme" description="Follows macOS unless you choose otherwise." htmlFor="theme">
          <Select id="theme" hideLabel label="Theme" value={s.general.theme} width={160}
            options={[{ value: 'system', label: 'System' }, { value: 'dark', label: 'Dark' }, { value: 'light', label: 'Light' }]}
            onChange={v => void updateSettings({ general: { theme: v } })} />
        </SettingsRow>
      </SettingsGroup>
      <SettingsGroup title="Conversation">
        <SettingsRow title="Reply length" description="How much Setshine says by default. You can always ask for more." htmlFor="length">
          <Select id="length" hideLabel label="Reply length" value={s.conversation.response_length} width={160}
            options={[{ value: 'short', label: 'Short' }, { value: 'medium', label: 'Medium' }, { value: 'long', label: 'Long' }]}
            onChange={v => void updateSettings({ conversation: { response_length: v } })} />
        </SettingsRow>
        <SettingsRow title="Emotional expression" htmlFor="expressiveness"
          description="How much feeling Setshine puts into its words and voice. It’s honest that it’s an AI: it expresses care and enthusiasm, it doesn’t claim to have feelings.">
          <Select id="expressiveness" hideLabel label="Emotional expression" value={s.conversation.expressiveness} width={160}
            options={[{ value: 'reserved', label: 'Reserved' }, { value: 'warm', label: 'Warm' }, { value: 'expressive', label: 'Expressive' }]}
            onChange={v => void updateSettings({ conversation: { expressiveness: v } })} />
        </SettingsRow>
        <SettingsRow title="Summarise older parts of long conversations" description="Uses the same model, so nothing goes anywhere new.">
          <Switch hideLabel label="Summarise older turns" checked={s.conversation.summarize_old_turns}
            onChange={v => void updateSettings({ conversation: { summarize_old_turns: v } })} />
        </SettingsRow>
      </SettingsGroup>
      <SettingsGroup title="Keyboard shortcuts">
        <SettingsRow title="Shortcuts" stacked>
          <div className="settings-shortcuts caption">
            {[['⌥Space', 'Hold to talk (in the Setshine window)'], ['Esc', 'Stop speaking or generating, then close overlays'],
              ['⌘N', 'New conversation'], ['⌘1–⌘5', 'Voice, History, Explore, Memory, Automation'], ['⌘,', 'Settings'], ['⌘\\', 'Collapse sidebar']]
              .map(([k, d]) => <React.Fragment key={k}><kbd className="ss-kbd">{k}</kbd><span>{d}</span></React.Fragment>)}
          </div>
        </SettingsRow>
      </SettingsGroup>
      <SettingsGroup title="About">
        <SettingsRow title={`Setshine ${version}`} description="A local-first AI companion. Runs on this Mac unless you choose a cloud model.">
          <Button variant="ghost" onClick={() => void updateSettings({ general: { onboarding_complete: false } }).then(() => setState({ onboarding: true }))}>Run setup again</Button>
        </SettingsRow>
      </SettingsGroup>
    </>
  );
}

// ───────────────────────────────────────────── AI Models

interface Catalog { name: string; label: string; approxGB: number; note: string; installed: boolean }
interface CloudStatus { provider: string; name: string; configured: boolean; source: string | null; model: string; consent: boolean }

function InstallDialog({ model, onClose }: { model: Catalog | null; onClose: () => void }) {
  const [progress, setProgress] = React.useState<{ status: string; pct: number | null } | null>(null);
  React.useEffect(() => {
    const off = (e: Event) => {
      const p = (e as CustomEvent).detail;
      if (p.model !== model?.name) return;
      setProgress({ status: p.status, pct: p.total ? Math.round((100 * (p.completed || 0)) / p.total) : null });
    };
    window.addEventListener('setshine:pull', off);
    return () => window.removeEventListener('setshine:pull', off);
  }, [model]);
  if (!model) return null;
  const running = !!progress && progress.status !== 'success';
  return (
    <Dialog open onClose={() => !running && onClose()} size="sm" icon="device" busy={running}
      title={`Install ${model.label}?`}
      description={`About ${model.approxGB} GB will be downloaded by Ollama and stored on this Mac. Ollama may choose a build optimised for Apple Silicon, so the final size can differ slightly.`}
      footer={<>
        <Button variant="secondary" onClick={onClose} disabled={running}>Cancel</Button>
        <Button variant="primary" loading={running} onClick={async () => {
          setProgress({ status: 'starting', pct: null });
          const r = await call('pull_model', model.name, model.approxGB);
          if (!r.ok) { setProgress(null); toastError(r.error); return; }
          toast({ tone: 'success', title: `${model.label} is installed` });
          void refreshModels();
          onClose();
        }}>Download {model.approxGB} GB</Button>
      </>}>
      {progress && <p className="caption" style={{ margin: 0, color: 'var(--fg-muted)' }}>{progress.status}{progress.pct !== null ? ` · ${progress.pct}%` : ''}</p>}
    </Dialog>
  );
}

function CloudProvider({ c, onChanged }: { c: CloudStatus; onChanged: () => void }) {
  const s = useStore(st => st.settings);
  const [key, setKey] = React.useState('');
  const [model, setModel] = React.useState(c.model);
  const [busy, setBusy] = React.useState<string | null>(null);
  const [result, setResult] = React.useState<{ ok: boolean; text: string } | null>(null);
  const save = async () => {
    setBusy('save');
    const r = await call('set_api_key', c.provider, key);
    setBusy(null);
    if (r.ok) { setKey(''); toast({ tone: 'success', title: `${c.name} key saved in your Keychain` }); onChanged(); } else toastError(r.error);
  };
  const test = async () => {
    setBusy('test'); setResult(null);
    const r = await call<{ text: string; latencyMs: number }>('test_provider', c.provider);
    setBusy(null);
    setResult(r.ok ? { ok: true, text: `Answered in ${Math.round(r.data.latencyMs)} ms.` } : { ok: false, text: [r.error.title, r.error.reason].filter(Boolean).join(' ') });
  };
  const status: Status = !c.configured ? 'not-configured' : s.privacy.local_only || !c.consent ? 'unavailable' : 'available';
  return (
    <>
      <SettingsRow title={c.name} description={c.configured
        ? (c.source === 'environment' ? 'Key from an environment variable.' : 'Key saved in your Keychain.')
        : 'Add an API key to use this provider. Keys are stored in your macOS Keychain, never in files.'}>
        <div className="settings-inline"><ProviderBadge provider={c.provider as any} locationOnly /><StatusIndicator status={status} /></div>
      </SettingsRow>
      <SettingsRow title="API key" stacked>
        <div className="list-edit">
          <Input type="password" autoComplete="off" spellCheck={false} placeholder={c.configured ? 'Replace the saved key' : 'Paste your API key'}
            value={key} onChange={e => setKey(e.target.value)} aria-label={`${c.name} API key`} />
          <Button onClick={save} loading={busy === 'save'} disabled={!key.trim()}>Save</Button>
          {c.configured && c.source === 'keychain' && (
            <Button variant="ghost" onClick={async () => { const r = await call('delete_api_key', c.provider); if (r.ok) onChanged(); else toastError(r.error); }}>Remove</Button>
          )}
        </div>
      </SettingsRow>
      <SettingsRow title="Model" description="The model ID exactly as the provider names it." stacked>
        <div className="list-edit">
          <Input value={model} onChange={e => setModel(e.target.value)} aria-label={`${c.name} model`} spellCheck={false} />
          <Button onClick={() => void updateSettings({ llm: { [c.provider]: { model } } }).then(() => refreshModels())} disabled={model === c.model || !model.trim()}>Save</Button>
          <Button variant="secondary" onClick={test} loading={busy === 'test'} disabled={!c.configured || s.privacy.local_only || !c.consent}>Test</Button>
        </div>
        {result && <p className="caption" role="status" style={{ margin: 'var(--space-2) 0 0', color: result.ok ? 'var(--success)' : 'var(--danger)' }}>{result.text}</p>}
        {(s.privacy.local_only || !c.consent) && c.configured && (
          <p className="caption" style={{ margin: 'var(--space-2) 0 0', color: 'var(--fg-muted)' }}>
            Allow {c.name} in <button type="button" className="ss-link" onClick={() => setState({ settingsSection: 'privacy' })}>Privacy</button> before testing or using it.
          </p>
        )}
      </SettingsRow>
    </>
  );
}

function Models() {
  const s = useStore(st => st.settings);
  const models = useStore(st => st.models);
  const [catalog, setCatalog] = React.useState<Catalog[]>([]);
  const [cloud, setCloud] = React.useState<CloudStatus[]>([]);
  const [installing, setInstalling] = React.useState<Catalog | null>(null);
  const load = React.useCallback(async () => {
    const [c, p] = await Promise.all([call<Catalog[]>('model_catalog'), call<CloudStatus[]>('cloud_providers')]);
    if (c.ok) setCatalog(c.data);
    if (p.ok) setCloud(p.data);
    void refreshModels();
  }, []);
  React.useEffect(() => { void load(); }, [load]);
  const local = models.filter(m => (m as any).location === 'local');
  const selected = `${s.llm.provider}:${s.llm.model}`;
  const choices: SelectOption[] = models.filter(m => m.status === 'available').map(m => ({ value: m.id, label: m.name, description: (m as any).location === 'cloud' ? 'Cloud' : 'On this Mac' }));
  const ollama = local.find(m => m.provider === 'ollama' && m.name === 'Ollama');
  return (
    <>
      <SettingsGroup title="Model in use">
        <SettingsRow title="Default model" description="Used for new replies. Cloud models send your messages to their provider." htmlFor="model">
          <Select id="model" hideLabel label="Default model" value={selected} options={choices.length ? choices : [{ value: selected, label: s.llm.model }]} width={240}
            onChange={async v => { const r = await call('select_model', v); if (r.ok) { setState({ settings: r.data }); void refreshModels(); } else toastError(r.error); }} />
        </SettingsRow>
        <SettingsRow title="Context length" description="How much of the conversation the model sees. Longer uses more memory on this Mac." htmlFor="ctx">
          <Select id="ctx" hideLabel label="Context length" value={String(s.llm.context_tokens)} width={160}
            options={[4096, 8192, 16384, 32768].map(n => ({ value: String(n), label: `${n / 1024}K tokens` }))}
            onChange={v => void updateSettings({ llm: { context_tokens: Number(v) } })} />
        </SettingsRow>
        <SettingsRow title="Model reasoning" description="Lets models that support it think before answering. Slower; the reasoning itself is never shown or spoken." htmlFor="reasoning">
          <Select id="reasoning" hideLabel label="Model reasoning" value={s.llm.reasoning} width={200}
            options={[{ value: 'off', label: 'Off' }, { value: 'deep_only', label: 'Deep Thinking mode only' }, { value: 'always', label: 'Always' }]}
            onChange={v => void updateSettings({ llm: { reasoning: v } })} />
        </SettingsRow>
        <SettingsRow title="Fallback" description="If the default model doesn’t answer, try another. Cloud fallback only happens for providers you’ve allowed in Privacy." htmlFor="fallback">
          <Select id="fallback" hideLabel label="Fallback" width={200}
            value={s.llm.fallback_enabled && s.llm.fallback_order[0] ? s.llm.fallback_order[0] : 'none'}
            options={[{ value: 'none', label: 'No fallback' }, ...['openai', 'anthropic', 'gemini'].filter(p => p !== s.llm.provider)
              .map(p => ({ value: p, label: { openai: 'OpenAI', anthropic: 'Anthropic', gemini: 'Google Gemini' }[p]!, description: 'Cloud' }))]}
            onChange={v => void updateSettings({ llm: { fallback_enabled: v !== 'none', fallback_order: v === 'none' ? [] : [v] } })} />
        </SettingsRow>
      </SettingsGroup>

      <SettingsGroup title="On this Mac" description="Local models run with Ollama. Nothing is downloaded without your approval.">
        <SettingsRow title="Ollama" description={ollama ? ollama.note : 'Running on this Mac.'}>
          <StatusIndicator status={ollama ? ollama.status : 'available'} />
        </SettingsRow>
        {local.filter(m => m.name !== 'Ollama').map(m => (
          <SettingsRow key={m.id} title={m.name} description={[m.resources, m.capabilities?.join(', ')].filter(Boolean).join(' · ')}>
            {m.id === selected ? <span className="settings-inline caption"><Icon name="check" size={14} />In use</span>
              : <Button size="sm" onClick={async () => { const r = await call('select_model', m.id); if (r.ok) { setState({ settings: r.data }); void refreshModels(); } else toastError(r.error); }}>Use</Button>}
          </SettingsRow>
        ))}
        {catalog.filter(c => !c.installed).map(c => (
          <SettingsRow key={c.name} title={c.label} description={`${c.note} About ${c.approxGB} GB.`}>
            <Button size="sm" variant="secondary" onClick={() => setInstalling(c)}>Install…</Button>
          </SettingsRow>
        ))}
      </SettingsGroup>

      <SettingsGroup title="Cloud" description="Optional. Each provider needs your own API key and may charge for use. Conversations with these models are sent to the provider’s servers.">
        {cloud.map(c => <CloudProvider key={c.provider} c={c} onChanged={load} />)}
      </SettingsGroup>
      <InstallDialog model={installing} onClose={() => { setInstalling(null); void load(); }} />
    </>
  );
}

// ───────────────────────────────────────────── Voice

interface Device { name: string; default: boolean; bluetooth: boolean }
interface Voice { id: string; name: string; language: string; gender?: string | null; quality?: string | null; provider: string; tags?: string[] }
interface SpeechFile { id: string; kind: string; label: string; note: string; sizeBytes: number; installed: boolean; selected?: boolean }

interface Engine { id: string; name: string; location: 'local' | 'cloud'; available: boolean; note?: string | null }

const ENGINE_COPY: Record<string, string> = {
  kokoro: 'Kokoro: natural neural voices, on this Mac.',
  system: 'The built-in macOS voices, on this Mac.',
  openai_tts: 'OpenAI’s voices. The text of each reply is sent to OpenAI.',
  elevenlabs: 'ElevenLabs voices. The text of each reply is sent to ElevenLabs.',
};
const FALLBACK_ENGINES: Engine[] = [
  { id: 'kokoro', name: 'Kokoro', location: 'local', available: true },
  { id: 'system', name: 'macOS voice', location: 'local', available: true },
];
const DEFAULT_VOICE: Record<string, string> = { kokoro: 'af_heart', system: '', openai_tts: 'alloy', elevenlabs: '' };
const HOTKEY_COPY: Record<string, string> = {
  on: 'Hold ⌥Space in any app to talk to Setshine. The microphone opens only while you hold it.',
  off: 'Off. ⌥Space works only while the Setshine window is in front.',
  taken: 'Another app is using ⌥Space, so it works only while the Setshine window is in front.',
  unavailable: 'Not available on this Mac. ⌥Space works while the Setshine window is in front.',
  'not-applicable': 'Available when Setshine runs as an app. ⌥Space works while its window is in front.',
};

const LANG_NAMES: Record<string, string> = { 'en-US': 'English (US)', 'en-GB': 'English (UK)', 'hi-IN': 'Hindi', 'es-ES': 'Spanish', 'fr-FR': 'French', 'it-IT': 'Italian', 'pt-BR': 'Portuguese (Brazil)', 'ja-JP': 'Japanese', 'zh-CN': 'Chinese' };

function voiceOption(v: Voice): SelectOption {
  const bits = [LANG_NAMES[v.language] || v.language, v.gender, v.quality ? `grade ${v.quality}` : null, v.tags?.includes('experimental') ? 'experimental' : null].filter(Boolean);
  return { value: v.id, label: v.name, description: bits.join(' · ') };
}

function VoiceSection() {
  const s = useStore(st => st.settings);
  const levels = useStore(st => st.levels);
  const [devices, setDevices] = React.useState<{ inputs: Device[]; outputs: Device[] } | null>(null);
  const [voices, setVoices] = React.useState<Voice[]>([]);
  const [files, setFiles] = React.useState<SpeechFile[]>([]);
  const [testing, setTesting] = React.useState(false);
  const [download, setDownload] = React.useState<SpeechFile | null>(null);
  const [previewing, setPreviewing] = React.useState<string | null>(null);
  const [sttMs, setSttMs] = React.useState<number | null>(null);
  const [engines, setEngines] = React.useState<Engine[]>([]);
  const [hotkey, setHotkey] = React.useState<string>('not-applicable');
  const [elevenKey, setElevenKey] = React.useState('');
  const [elevenConfigured, setElevenConfigured] = React.useState(false);
  const load = React.useCallback(async () => {
    const [d, v, f, m, e, h, k] = await Promise.all([
      call<{ inputs: Device[]; outputs: Device[] }>('list_audio_devices'), call<Voice[]>('list_voices'), call<SpeechFile[]>('speech_files'),
      call<any>('get_metrics'), call<Engine[]>('voice_providers'), call<string>('get_hotkey_status'),
      call<{ configured: boolean }>('secret_status', 'elevenlabs'),
    ]);
    if (d.ok) setDevices(d.data);
    if (v.ok) setVoices(v.data);
    if (f.ok) setFiles(f.data);
    if (m.ok) setSttMs(m.data.series?.stt_latency?.p50 ?? null);
    if (e.ok) setEngines(e.data);
    if (h.ok) setHotkey(h.data);
    if (k.ok) setElevenConfigured(k.data.configured);
  }, []);
  React.useEffect(() => { void load(); }, [load, s.voice.tts_provider, s.voice.global_shortcut, s.privacy]);
  React.useEffect(() => () => { void call('mic_test', false); }, []);
  const v = s.voice;
  const ttsVoices = voices.filter(x => x.provider === v.tts_provider || (v.tts_provider === 'system' && x.provider === 'system'));
  const englishish = ttsVoices.filter(x => !x.language.startsWith('hi'));
  const hindi = ttsVoices.filter(x => x.language.startsWith('hi'));
  const whisperFiles = files.filter(f => f.kind === 'whisper');
  const inputBluetooth = devices?.inputs.find(d => (v.input_device ? d.name === v.input_device : d.default))?.bluetooth;
  const preview = async (voice: string) => {
    setPreviewing(voice);
    const r = await call('preview_voice', voice);
    setPreviewing(null);
    if (!r.ok) toastError(r.error);
  };
  const deviceOptions = (list: Device[] = []) => [{ value: '', label: 'System default' }, ...list.map(d => ({ value: d.name, label: d.name, description: d.bluetooth ? 'Bluetooth' : undefined }))];
  return (
    <>
      <SettingsGroup title="Talking">
        <SettingsRow title="Talk mode" description={v.talk_mode === 'hands_free'
          ? 'The microphone stays on while Setshine is open, and the menu-bar indicator shows it. Mute any time.'
          : 'Setshine listens only while you hold ⌥Space or the mic button (or tap once to start, again to send).'} htmlFor="talk">
          <Select id="talk" hideLabel label="Talk mode" value={v.talk_mode} width={180}
            options={[{ value: 'push_to_talk', label: 'Push-to-talk' }, { value: 'hands_free', label: 'Hands-free' }]}
            onChange={x => void updateSettings({ voice: { talk_mode: x } })} />
        </SettingsRow>
        <SettingsRow title="Talk from any app" description={HOTKEY_COPY[hotkey] ?? HOTKEY_COPY['not-applicable']}>
          <Switch hideLabel label="Talk from any app" checked={v.global_shortcut}
            onChange={x => void updateSettings({ voice: { global_shortcut: x } }).then(() => window.setTimeout(() => void load(), 400))} />
        </SettingsRow>
        <SettingsRow title="Interruption" description="In hands-free mode, talk over Setshine to stop it and say something new; ⌥Space and Esc always work. With speakers instead of headphones, Setshine tells its own voice from yours by loudness, so speak close to the Mac or use headphones." htmlFor="interrupt">
          <Select id="interrupt" hideLabel label="Interruption" value={v.interruption} width={220}
            options={[{ value: 'speech', label: 'Interrupt when I speak' }, { value: 'key_only', label: 'Only with ⌥Space' }]}
            onChange={x => void updateSettings({ voice: { interruption: x } })} />
        </SettingsRow>
        <SettingsRow title="Spoken replies" description="Speak replies to voice messages. Typed messages always get text-only replies.">
          <Switch hideLabel label="Spoken replies" checked={v.spoken_replies} onChange={x => void updateSettings({ voice: { spoken_replies: x } })} />
        </SettingsRow>
      </SettingsGroup>

      <SettingsGroup title="Microphone and speaker">
        <SettingsRow title="Microphone" htmlFor="mic">
          <Select id="mic" hideLabel label="Microphone" value={v.input_device ?? ''} options={deviceOptions(devices?.inputs)} width={240}
            onChange={x => void updateSettings({ voice: { input_device: x || null } })} />
        </SettingsRow>
        {inputBluetooth && (
          <SettingsRow title="Bluetooth microphone" description="Using a Bluetooth headset’s mic switches it to a low-quality call mode, which makes Setshine’s voice sound muffled and can clip your first word. For the best sound, choose the Mac’s built-in microphone and keep the headset for listening." />
        )}
        <SettingsRow title="Test microphone" description={testing ? 'Speak — the bars follow your voice.' : 'Shows a live level. Nothing is recorded.'}>
          <div className="settings-inline">
            {testing && <div className="settings-viz"><AudioVisualizer levels={levels} bars={28} source="mic" label="Microphone level" /></div>}
            <Button onClick={async () => { const r = await call('mic_test', !testing); if (r.ok) setTesting(!testing); else toastError(r.error); }}>{testing ? 'Stop test' : 'Test'}</Button>
          </div>
        </SettingsRow>
        <SettingsRow title="Speaker" htmlFor="out">
          <Select id="out" hideLabel label="Speaker" value={v.output_device ?? ''} options={deviceOptions(devices?.outputs)} width={240}
            onChange={x => void updateSettings({ voice: { output_device: x || null } })} />
        </SettingsRow>
      </SettingsGroup>

      <SettingsGroup title="Speech recognition" description="whisper.cpp, on this Mac. Audio is deleted right after it’s transcribed.">
        <SettingsRow title="Language" description={`Auto-detect understands English, Hindi and Hinglish but takes about a second longer per message than a fixed language.${sttMs ? ` Typical transcription here: ${(sttMs / 1000).toFixed(1)} s.` : ''}`} htmlFor="lang">
          <Select id="lang" hideLabel label="Language" value={v.language} width={200}
            options={[{ value: 'auto', label: 'Auto-detect' }, { value: 'en', label: 'English' }, { value: 'hi', label: 'Hindi / Hinglish' }]}
            onChange={x => void updateSettings({ voice: { language: x } })} />
        </SettingsRow>
        <SettingsRow title="Recognition model" htmlFor="stt">
          <Select id="stt" hideLabel label="Recognition model" width={260}
            value={whisperFiles.find(f => f.selected)?.id ?? ''}
            options={whisperFiles.map(f => ({ value: f.id, label: f.label, description: f.installed ? f.note : `Not downloaded · ${mb(f.sizeBytes)}` }))}
            onChange={id => { const f = whisperFiles.find(x => x.id === id); if (!f) return; if (f.installed) void call('select_stt_model', id).then(r => r.ok ? setState({ settings: r.data }) : toastError(r.error)); else setDownload(f); }} />
        </SettingsRow>
      </SettingsGroup>

      <SettingsGroup title="Setshine’s voice">
        <SettingsRow title="Voice engine" description={ENGINE_COPY[v.tts_provider] ?? ''} htmlFor="engine">
          <Select id="engine" hideLabel label="Voice engine" value={v.tts_provider} width={220}
            options={(engines.length ? engines : FALLBACK_ENGINES)
              .map(e => ({ value: e.id, label: e.location === 'cloud' ? `${e.name} (cloud)` : e.name, disabled: !e.available && e.id !== v.tts_provider, description: e.note ?? (e.location === 'cloud' ? 'Reply text is sent to the provider' : 'On this Mac') }))}
            onChange={x => void updateSettings({ voice: { tts_provider: x, voice: DEFAULT_VOICE[x] ?? '', hindi_voice: x === 'kokoro' ? 'hf_alpha' : '' } })} />
        </SettingsRow>
        {v.tts_provider !== 'kokoro' && v.tts_provider !== 'system' && !engines.find(e => e.id === v.tts_provider)?.available && (
          <SettingsRow title="This voice can't be used right now" description={`${engines.find(e => e.id === v.tts_provider)?.note ?? ''} Until then Setshine speaks with the macOS voice.`} />
        )}
        <SettingsRow title="Voice" description="Used for English and most replies." htmlFor="voice">
          <div className="settings-inline">
            <Select id="voice" hideLabel label="Voice" value={v.voice} options={englishish.map(voiceOption)} width={240}
              onChange={x => void updateSettings({ voice: { voice: x } })} />
            <Button icon="play" onClick={() => preview(v.voice)} loading={previewing === v.voice}>Preview</Button>
          </div>
        </SettingsRow>
        {v.tts_provider === 'kokoro' && (
          <SettingsRow title="Hindi voice" description="Used automatically for sentences written in Devanagari." htmlFor="hvoice">
            <div className="settings-inline">
              <Select id="hvoice" hideLabel label="Hindi voice" value={v.hindi_voice} options={hindi.map(voiceOption)} width={240}
                onChange={x => void updateSettings({ voice: { hindi_voice: x } })} />
              <Button icon="play" onClick={() => preview(v.hindi_voice)} loading={previewing === v.hindi_voice}>Preview</Button>
            </div>
          </SettingsRow>
        )}
        <SettingsRow title="Speaking rate" description={`${v.speech_rate.toFixed(2)}×`} htmlFor="rate">
          <input id="rate" className="settings-range" type="range" min={0.7} max={1.4} step={0.05} value={v.speech_rate}
            onChange={e => void updateSettings({ voice: { speech_rate: Number(e.target.value) } })} />
        </SettingsRow>
      </SettingsGroup>

      <SettingsGroup title="Cloud voices (optional)" description="Paid voices from other companies. Each sentence Setshine speaks is sent to them, so they also need your permission in Settings › Privacy.">
        <SettingsRow title="OpenAI voice" description="Uses the OpenAI key from Settings › AI Models." />
        <SettingsRow title="ElevenLabs API key" description={elevenConfigured ? 'Saved in your Keychain.' : 'Saved in your Keychain, never in a file.'} stacked>
          <div className="list-edit">
            <Input type="password" autoComplete="off" spellCheck={false} aria-label="ElevenLabs API key" value={elevenKey}
              placeholder={elevenConfigured ? 'Replace the saved key' : 'Paste your ElevenLabs key'} onChange={e => setElevenKey(e.target.value)} />
            <Button disabled={!elevenKey.trim()} onClick={async () => {
              const r = await call('set_api_key', 'elevenlabs', elevenKey);
              if (r.ok) { setElevenKey(''); toast({ tone: 'success', title: 'ElevenLabs key saved in your Keychain' }); void load(); } else toastError(r.error);
            }}>Save</Button>
            {elevenConfigured && <Button variant="ghost" onClick={async () => { const r = await call('delete_api_key', 'elevenlabs'); if (r.ok) void load(); else toastError(r.error); }}>Remove</Button>}
          </div>
        </SettingsRow>
      </SettingsGroup>

      <SettingsGroup title="Listening detail">
        <SettingsRow title="Pause before replying" description={`In hands-free mode, Setshine waits this long after you stop talking: ${v.vad.end_silence_s.toFixed(2)} s.`} htmlFor="silence">
          <input id="silence" className="settings-range" type="range" min={0.4} max={1.6} step={0.05} value={v.vad.end_silence_s}
            onChange={e => void updateSettings({ voice: { vad: { end_silence_s: Number(e.target.value) } } })} />
        </SettingsRow>
        <SettingsRow title="Interruption sensitivity" description="Higher reacts faster; lower ignores more background noise and echo." htmlFor="sens">
          <input id="sens" className="settings-range" type="range" min={0} max={1} step={0.1} value={v.vad.sensitivity}
            onChange={e => void updateSettings({ voice: { vad: { sensitivity: Number(e.target.value) } } })} />
        </SettingsRow>
      </SettingsGroup>
      {download && (
        <ConfirmDialog open tone="neutral" title={`Download ${download.label}?`}
          description={`${mb(download.sizeBytes)} will be downloaded from Hugging Face, checked against its published checksum, and stored on this Mac.`}
          confirmLabel={`Download ${mb(download.sizeBytes)}`} onClose={() => setDownload(null)}
          onConfirm={async () => {
            const r = await call('download_model_file', download.id, download.sizeBytes);
            if (!r.ok) { toastError(r.error); return false; }
            const sel = await call<any>('select_stt_model', download.id);
            if (sel.ok) setState({ settings: sel.data });
            toast({ tone: 'success', title: `${download.label} is ready` });
            void load();
            return true;
          }} />
      )}
    </>
  );
}

// ───────────────────────────────────────────── Privacy

function Privacy() {
  const s = useStore(st => st.settings);
  const [confirm, setConfirm] = React.useState(false);
  const [cloudAsk, setCloudAsk] = React.useState<string | null>(null);
  const p = s.privacy;
  const names: Record<string, string> = { openai: 'OpenAI', anthropic: 'Anthropic', gemini: 'Google Gemini', elevenlabs: 'ElevenLabs' };
  return (
    <>
      <SettingsGroup title="Where your data goes">
        <SettingsRow title="Local-only mode" description="Nothing leaves this Mac: cloud models and cloud voices are blocked. On by default.">
          <Switch hideLabel label="Local-only mode" checked={p.local_only} onChange={x => void updateSettings({ privacy: { local_only: x } })} />
        </SettingsRow>
        {['openai', 'anthropic', 'gemini', 'elevenlabs'].map(id => (
          <SettingsRow key={id} title={`Allow ${names[id]}`} disabled={p.local_only}
            description={id === 'elevenlabs'
              ? 'If you choose an ElevenLabs voice, the text of each sentence Setshine speaks is sent to ElevenLabs.'
              : `Messages in conversations that use ${names[id]} models — plus the memories relevant to them — are sent to ${names[id]}.${id === 'openai' ? ' Also covers the OpenAI voice, which receives the text it speaks.' : ''}`}>
            <Switch hideLabel label={`Allow ${names[id]}`} disabled={p.local_only} checked={!!p.cloud_consent[id]}
              onChange={x => x ? setCloudAsk(id) : void updateSettings({ privacy: { cloud_consent: { ...p.cloud_consent, [id]: false } } })} />
          </SettingsRow>
        ))}
      </SettingsGroup>
      <SettingsGroup title="History and memory">
        <SettingsRow title="Keep conversation history" description="Saved on this Mac so you can search and reopen conversations.">
          <Switch hideLabel label="Keep conversation history" checked={p.history_enabled} onChange={x => void updateSettings({ privacy: { history_enabled: x } })} />
        </SettingsRow>
        <SettingsRow title="Delete conversations older than" disabled={!p.history_enabled} htmlFor="retention">
          <Select id="retention" hideLabel label="Retention" value={String(p.history_retention_days)} width={160} disabled={!p.history_enabled}
            options={[{ value: '7', label: '7 days' }, { value: '30', label: '30 days' }, { value: '90', label: '90 days' }, { value: '365', label: '1 year' }, { value: '0', label: 'Keep forever' }]}
            onChange={x => void updateSettings({ privacy: { history_retention_days: Number(x) } })} />
        </SettingsRow>
        <SettingsRow title="Long-term memory" description="Facts you approve, used to personalise replies.">
          <Switch hideLabel label="Long-term memory" checked={s.memory.enabled} onChange={x => void updateSettings({ memory: { enabled: x } })} />
        </SettingsRow>
        <SettingsRow title="Audio recordings" description="Not kept. Each utterance is written to a private temporary file for transcription and deleted immediately after." />
      </SettingsGroup>
      <SettingsGroup title="Your data">
        <SettingsRow title="Data folder" description="Settings, history, memories and downloaded voice models.">
          <Button icon="external" onClick={() => void call('open_data_folder')}>Show in Finder</Button>
        </SettingsRow>
        <SettingsRow title="Delete all data" description="Removes every conversation, memory and the tool log. Settings, API keys and models stay.">
          <Button variant="danger" onClick={() => setConfirm(true)}>Delete all data…</Button>
        </SettingsRow>
      </SettingsGroup>
      <ConfirmDialog open={confirm} onClose={() => setConfirm(false)} title="Delete all conversations, memories and the tool log?"
        description="This can’t be undone." confirmLabel="Delete all data"
        onConfirm={async () => {
          const r = await call<{ conversations: number; memories: number }>('delete_all_data');
          if (!r.ok) { toast({ tone: 'danger', title: 'Nothing was removed.', description: r.error.title }); return false; }
          toast({ tone: 'success', title: `Deleted ${r.data.conversations} conversations and ${r.data.memories} memories` });
          setState({ recents: [] });
          return true;
        }} />
      {cloudAsk && (
        <ConfirmDialog open tone="warning" title={`Allow ${names[cloudAsk]} to receive your messages?`}
          description={cloudAsk === 'elevenlabs'
            ? 'When you choose an ElevenLabs voice, the text of each reply Setshine speaks is sent to ElevenLabs’ servers and handled under their terms. Local voices are unaffected.'
            : `When you choose a ${names[cloudAsk]} model, your messages in that conversation and the memories relevant to them are sent to ${names[cloudAsk]}’s servers and handled under their terms. Local models are unaffected.`}
          confirmLabel={`Allow ${names[cloudAsk]}`} onClose={() => setCloudAsk(null)}
          onConfirm={async () => updateSettings({ privacy: { cloud_consent: { ...p.cloud_consent, [cloudAsk]: true } } })} />
      )}
    </>
  );
}

// ───────────────────────────────────────────── Diagnostics

function Diagnostics() {
  const [d, setD] = React.useState<any | null>(null);
  const load = React.useCallback(async () => { const r = await call<any>('get_diagnostics'); if (r.ok) setD(r.data); else toastError(r.error); }, []);
  React.useEffect(() => { void load(); }, [load]);
  if (!d) return <SettingsGroup title="Checking…"><SettingsRow title="Collecting status from providers" /></SettingsGroup>;
  const mic = d.permissions.microphone as string;
  const series = Object.entries(d.metrics.series as Record<string, any>);
  return (
    <>
      <SettingsGroup title="Providers">
        <SettingsRow title="Ollama" description={d.ollama.running ? `Version ${d.ollama.version} · ${d.ollama.models.length} model(s)` : 'Not running. Open the Ollama app.'}>
          <StatusIndicator status={d.ollama.running ? 'available' : 'unavailable'} />
        </SettingsRow>
        {d.ollama.loaded.map((m: any) => (
          <SettingsRow key={m.name} title={`Loaded: ${m.name}`} description={`Using ${gb(m.size)} of memory. Ollama unloads it after ${d.keepAlive} without use.`} />
        ))}
        <SettingsRow title="Speech recognition" description={d.speech.stt.detail}><StatusIndicator status={d.speech.stt.status} /></SettingsRow>
        <SettingsRow title="Voice" description={`${d.speech.tts.name} · ${d.speech.tts.detail ?? ''}`}><StatusIndicator status={d.speech.tts.status} /></SettingsRow>
        <SettingsRow title="Global ⌥Space shortcut" description={HOTKEY_COPY[d.hotkey] ?? d.hotkey}>
          <StatusIndicator status={d.hotkey === 'on' ? 'available' : d.hotkey === 'taken' ? 'error' : 'unavailable'}
            label={d.hotkey === 'on' ? 'On' : d.hotkey === 'taken' ? 'Taken by another app' : 'Off'} />
        </SettingsRow>
      </SettingsGroup>
      <SettingsGroup title="Permissions" description="Setshine can’t change these. macOS asks you, and you can change them in System Settings.">
        <SettingsRow title="Microphone" description={mic === 'granted' ? 'Allowed' : mic === 'denied' ? 'Not allowed. Setshine can’t hear you.' : 'Not decided yet. macOS will ask the first time you talk.'}>
          <div className="settings-inline">
            <StatusIndicator status={mic === 'granted' ? 'available' : mic === 'denied' ? 'unavailable' : 'not-configured'} label={mic === 'granted' ? 'Granted' : mic === 'denied' ? 'Denied' : 'Not decided'} />
            {mic !== 'granted' && <Button size="sm" onClick={() => void call('open_settings_pane', 'microphone')}>Open System Settings</Button>}
          </div>
        </SettingsRow>
      </SettingsGroup>
      <SettingsGroup title="Performance" description="Measured on this Mac during this session. Nothing is estimated.">
        {series.length === 0 ? <SettingsRow title="No measurements yet" description="Have a conversation, then come back." /> : series.map(([k, m]) => (
          <SettingsRow key={k} title={m.label} description={`${m.count} sample${m.count === 1 ? '' : 's'}`}>
            <span className="settings-kv">{k === 'llm_tokens_per_s' ? `${m.last} tok/s (median ${m.p50})` : `${m.last} ms (median ${m.p50})`}</span>
          </SettingsRow>
        ))}
      </SettingsGroup>
      <SettingsGroup title="System">
        <SettingsRow title="This Mac" description={`macOS ${d.macos} · ${d.machine} · ${d.memoryGB} GB memory · ${d.diskFreeGB} GB free`} />
        <SettingsRow title="Audio devices" description={`${d.audio.inputs?.length ?? 0} inputs, ${d.audio.outputs?.length ?? 0} outputs`} />
        <SettingsRow title="Data folder" stacked><span className="settings-kv">{d.dataDir}</span></SettingsRow>
        {d.settingsProblem && <SettingsRow title="Settings were reset" description={d.settingsProblem} />}
      </SettingsGroup>
      <SettingsGroup title="Recent warnings and errors" description="Content and keys are redacted.">
        <SettingsRow title="Log" stacked>
          {d.recentErrors.length ? <pre className="settings-log">{d.recentErrors.join('\n')}</pre> : <span className="caption">None.</span>}
        </SettingsRow>
      </SettingsGroup>
      <div><Button icon="retry" onClick={load}>Refresh</Button></div>
    </>
  );
}

export function SettingsScreen() {
  const section = useStore(s => s.settingsSection);
  const settings = useStore(s => s.settings);
  if (!settings) return null;
  const current = SECTIONS.find(x => x.id === section) ?? SECTIONS[0];
  return (
    <div className="settings">
      <nav className="settings-nav" aria-label="Settings sections">
        {SECTIONS.map(x => (
          <button key={x.id} type="button" className={'ss-nav' + (x.id === current.id ? ' is-active' : '')} aria-current={x.id === current.id ? 'page' : undefined}
            onClick={() => setState({ settingsSection: x.id })}>
            <Icon name={x.icon} /><span className="ss-nav-label">{x.label}</span>
          </button>
        ))}
      </nav>
      <div className="settings-body">
        <div className="settings-body-inner">
          <h1 className="title">{current.label}</h1>
          {current.id === 'general' && <General />}
          {current.id === 'models' && <Models />}
          {current.id === 'voice' && <VoiceSection />}
          {current.id === 'privacy' && <Privacy />}
          {current.id === 'automation' && <ToolSettings />}
          {current.id === 'diagnostics' && <Diagnostics />}
        </div>
      </div>
    </div>
  );
}
