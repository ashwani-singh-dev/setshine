import * as React from 'react';
import { Button, EmptyState, ErrorState, Icon, IconButton, Input, Select, Skeleton, Switch } from '../ds';
import { call, type ErrorPayload } from '../api';
import { ConfirmDialog } from '../components/Overlays';
import { setState, toast, toastError, updateSettings, useStore } from '../store';

interface Memory { id: string; text: string; kind: string; source?: string | null; createdAt: string; updatedAt: string }

const KINDS = [
  { value: 'about', label: 'About you' },
  { value: 'preference', label: 'Preferences' },
  { value: 'person', label: 'People' },
  { value: 'project', label: 'Projects' },
  { value: 'other', label: 'Other' },
];

function Row({ m, dimmed, onChanged, onDeleted }: { m: Memory; dimmed: boolean; onChanged: (m: Memory) => void; onDeleted: (id: string) => void }) {
  const [editing, setEditing] = React.useState(false);
  const [text, setText] = React.useState(m.text);
  const [pending, setPending] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const save = async () => {
    setPending(true); setError(null);
    const r = await call<Memory>('update_memory', m.id, text, null);
    setPending(false);
    if (r.ok) { onChanged(r.data); setEditing(false); } else setError(r.error.title);
  };
  const remove = async () => {
    setPending(true);
    const r = await call('delete_memory', m.id);
    setPending(false);
    if (r.ok) onDeleted(m.id); else toastError(r.error);
  };
  if (editing) {
    return (
      <div className={'list-row' + (pending ? ' is-pending' : '')}>
        <div className="list-edit">
          <Input value={text} onChange={e => setText(e.target.value)} error={error ?? undefined} aria-label="Memory text" autoFocus
            maxLength={500} onKeyDown={e => { if (e.key === 'Enter') void save(); if (e.key === 'Escape') setEditing(false); }} />
          <Button size="md" variant="primary" onClick={save} loading={pending} disabled={!text.trim()}>Save</Button>
          <Button size="md" variant="ghost" onClick={() => { setEditing(false); setText(m.text); setError(null); }} disabled={pending}>Cancel</Button>
        </div>
      </div>
    );
  }
  const date = new Date(m.createdAt).toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' });
  return (
    <div className={'list-row' + (pending ? ' is-pending' : '') + (dimmed ? ' is-dimmed' : '')}>
      <div className="list-main">
        <span className="list-title is-wrap app-selectable">{m.text}</span>
        <span className="list-sub">{m.source ? `From “${m.source}” · ` : ''}{date}</span>
      </div>
      <div className="list-actions">
        <IconButton icon="edit" label="Edit memory" size="sm" onClick={() => setEditing(true)} />
        <IconButton icon="trash" label="Delete memory" size="sm" onClick={remove} />
      </div>
    </div>
  );
}

export function MemoryScreen() {
  const enabled = useStore(s => s.settings?.memory?.enabled ?? true);
  const [query, setQuery] = React.useState('');
  const [items, setItems] = React.useState<Memory[] | null>(null);
  const [error, setError] = React.useState<ErrorPayload | null>(null);
  const [newText, setNewText] = React.useState('');
  const [newKind, setNewKind] = React.useState('preference');
  const [adding, setAdding] = React.useState(false);
  const [confirmAll, setConfirmAll] = React.useState(false);

  const load = React.useCallback(async (q: string) => {
    setError(null);
    const r = await call<Memory[]>('list_memories', q);
    if (r.ok) setItems(r.data); else setError(r.error);
  }, []);
  React.useEffect(() => { const t = window.setTimeout(() => void load(query), query ? 200 : 0); return () => window.clearTimeout(t); }, [query, load]);

  const add = async () => {
    setAdding(true);
    const r = await call<Memory>('add_memory', newText, newKind);
    setAdding(false);
    if (r.ok) { setItems(list => [r.data, ...(list ?? [])]); setNewText(''); } else toastError(r.error);
  };

  const list = items ?? [];
  return (
    <div className="page">
      <div className="page-inner">
        <div className="page-head">
          <h1 className="title">Memory</h1>
          <Switch checked={enabled} label="Long-term memory" onChange={v => void updateSettings({ memory: { enabled: v } })} />
        </div>
        <p className="page-sub caption">Saved on this Mac. Setshine uses these to personalise replies, and only saves what you approve.</p>
        {!enabled && (
          <div className="app-banner is-info"><Icon name="info" size={16} />
            <div className="app-banner-body"><span className="app-banner-title">Memory is off.</span>
              <span className="app-banner-desc">Existing memories are kept but not used, and nothing new is saved.</span></div>
          </div>
        )}
        {enabled && (
          <div className="list"><div className="list-row">
            <div className="list-edit">
              <Input placeholder="Add something for Setshine to remember" value={newText} onChange={e => setNewText(e.target.value)} maxLength={500}
                aria-label="New memory" onKeyDown={e => { if (e.key === 'Enter' && newText.trim()) void add(); }} />
              <Select value={newKind} options={KINDS} onChange={setNewKind} hideLabel label="Kind" width={150} />
              <Button variant="secondary" icon="plus" onClick={add} loading={adding} disabled={!newText.trim()}>Add</Button>
            </div>
          </div></div>
        )}
        <div className="page-head">
          <Input icon="search" placeholder="Search memories" value={query} onChange={e => setQuery(e.target.value)} aria-label="Search memories" />
          {list.length > 0 && <Button variant="ghost" icon="trash" onClick={() => setConfirmAll(true)}>Delete all…</Button>}
        </div>
        {error ? (
          <ErrorState layout="inline" title="Memories couldn’t be loaded." action={<Button icon="retry" onClick={() => load(query)}>Retry</Button>} />
        ) : items === null ? (
          <Skeleton variant="text" lines={5} label="Loading memories" />
        ) : list.length === 0 ? (
          <EmptyState icon="memory" title={query ? 'No matches' : 'Nothing remembered yet'}
            description={query ? 'Try other words.' : 'Add something above, or ask Setshine to remember it during a conversation. You’ll approve each one.'} />
        ) : KINDS.map(k => {
          const rows = list.filter(m => m.kind === k.value);
          if (!rows.length) return null;
          return (
            <section key={k.value} className="page-group">
              <div className="ss-eyebrow">{k.label}</div>
              <div className="list">
                {rows.map(m => <Row key={m.id} m={m} dimmed={!enabled}
                  onChanged={u => setItems(l => l?.map(x => x.id === u.id ? u : x) ?? null)}
                  onDeleted={id => setItems(l => l?.filter(x => x.id !== id) ?? null)} />)}
              </div>
            </section>
          );
        })}
        <p className="caption" style={{ color: 'var(--fg-subtle)', margin: 0 }}>
          Conversation history retention lives in <button type="button" className="ss-link" onClick={() => setState({ nav: 'settings', settingsSection: 'privacy' })}>Settings › Privacy</button>.
        </p>
      </div>
      <ConfirmDialog open={confirmAll} onClose={() => setConfirmAll(false)}
        title={`Delete ${list.length} memor${list.length === 1 ? 'y' : 'ies'}?`}
        description="They’re removed from this Mac and can’t be recovered."
        confirmLabel={`Delete ${list.length} memor${list.length === 1 ? 'y' : 'ies'}`}
        onConfirm={async () => {
          const r = await call<number>('delete_all_memories');
          if (!r.ok) { toast({ tone: 'danger', title: 'Nothing was removed.', description: r.error.title }); return false; }
          setItems([]);
          toast({ tone: 'success', title: `Deleted ${r.data} memor${r.data === 1 ? 'y' : 'ies'}` });
          return true;
        }} />
    </div>
  );
}
