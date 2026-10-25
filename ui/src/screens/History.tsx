import * as React from 'react';
import { Button, EmptyState, ErrorState, IconButton, Input, Skeleton } from '../ds';
import { call, type ErrorPayload } from '../api';
import { ConfirmDialog } from '../components/Overlays';
import { refreshRecents, setState, toast, toastError, type Recent } from '../store';

const MODE_LABEL: Record<string, string> = {
  companion: 'Companion', deep: 'Deep Thinking', tutor: 'Tutor', brainstorm: 'Brainstorming', technical: 'Technical',
};

function bucket(iso: string): string {
  const d = new Date(iso);
  const start = new Date(); start.setHours(0, 0, 0, 0);
  const day = 86_400_000;
  if (d.getTime() >= start.getTime()) return 'Today';
  if (d.getTime() >= start.getTime() - day) return 'Yesterday';
  if (d.getTime() >= start.getTime() - 7 * day) return 'Previous 7 days';
  return 'Older';
}

function when(iso: string): string {
  const d = new Date(iso);
  const today = new Date().toDateString() === d.toDateString();
  return today ? d.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) : d.toLocaleDateString([], { month: 'short', day: 'numeric' });
}

export function HistoryScreen() {
  const [query, setQuery] = React.useState('');
  const [items, setItems] = React.useState<Recent[] | null>(null);
  const [error, setError] = React.useState<ErrorPayload | null>(null);
  const [hidden, setHidden] = React.useState<Set<string>>(new Set());
  const [confirmAll, setConfirmAll] = React.useState(false);

  const load = React.useCallback(async (q: string) => {
    setError(null);
    const r = await call<Recent[]>('list_conversations', q);
    if (r.ok) setItems(r.data); else setError(r.error);
  }, []);
  React.useEffect(() => {
    const t = window.setTimeout(() => void load(query), query ? 200 : 0);
    return () => window.clearTimeout(t);
  }, [query, load]);

  const open = async (id: string) => {
    const r = await call('open_conversation', id);
    if (r.ok) setState({ nav: 'voice' }); else toastError(r.error);
  };

  // Deleting one conversation hides it at once and commits after the Undo window.
  const remove = (c: Recent) => {
    setHidden(h => new Set(h).add(c.id));
    let undone = false;
    const unhide = () => setHidden(h => { const n = new Set(h); n.delete(c.id); return n; });
    toast({ tone: 'neutral', title: 'Conversation deleted', description: c.title, undo: () => { undone = true; unhide(); } }, 5000);
    window.setTimeout(async () => {
      if (undone) return;
      const r = await call('delete_conversation', c.id);
      if (!r.ok) { unhide(); toastError(r.error); return; }
      setItems(list => list?.filter(x => x.id !== c.id) ?? null);
      void refreshRecents();
    }, 5200);
  };

  const visible = (items ?? []).filter(c => !hidden.has(c.id));
  const groups = ['Today', 'Yesterday', 'Previous 7 days', 'Older']
    .map(name => ({ name, rows: visible.filter(c => bucket(c.updated_at) === name) }))
    .filter(g => g.rows.length);

  return (
    <div className="page">
      <div className="page-inner">
        <div className="page-head">
          <h1 className="title">History</h1>
          {visible.length > 0 && <Button variant="ghost" icon="trash" onClick={() => setConfirmAll(true)}>Delete all…</Button>}
        </div>
        <Input icon="search" placeholder="Search conversations" value={query} onChange={e => setQuery(e.target.value)} aria-label="Search conversations" />
        {error ? (
          <ErrorState layout="inline" title="History couldn’t be loaded." description={error.reason ?? undefined}
            action={<Button onClick={() => load(query)} icon="retry">Retry</Button>} />
        ) : items === null ? (
          <Skeleton variant="text" lines={6} label="Loading conversations" />
        ) : visible.length === 0 ? (
          query
            ? <EmptyState icon="search" title="No matches" description="Try other words." />
            : <EmptyState icon="history" title="No conversations" description="Conversations are kept on this Mac according to your retention setting."
                action={<Button variant="primary" icon="voice" onClick={() => setState({ nav: 'voice' })}>Start talking</Button>} />
        ) : groups.map(g => (
          <section key={g.name} className="page-group">
            <div className="ss-eyebrow">{g.name}</div>
            <div className="list">
              {g.rows.map(c => (
                <div key={c.id} className="list-row is-button" role="button" tabIndex={0}
                  onClick={() => open(c.id)} onKeyDown={e => { if (e.key === 'Enter') void open(c.id); }}>
                  <div className="list-main">
                    <span className="list-title">{c.title}</span>
                    {c.preview && c.preview !== c.title && <span className="list-sub">{c.preview}</span>}
                  </div>
                  <div className="list-side">
                    <span>{MODE_LABEL[c.mode] ?? c.mode}</span><span aria-hidden="true">·</span><time>{when(c.updated_at)}</time>
                    <div className="list-actions">
                      <IconButton icon="trash" label={`Delete “${c.title}”`} size="sm" onClick={e => { e.stopPropagation(); remove(c); }} />
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </section>
        ))}
      </div>
      <ConfirmDialog open={confirmAll} onClose={() => setConfirmAll(false)}
        title={`Delete ${visible.length} conversation${visible.length === 1 ? '' : 's'}?`}
        description="They’re removed from this Mac and can’t be recovered. Memories you approved are kept."
        confirmLabel={`Delete ${visible.length} conversation${visible.length === 1 ? '' : 's'}`}
        onConfirm={async () => {
          const r = await call<number>('delete_all_conversations');
          if (!r.ok) { toastError({ ...r.error, title: 'Nothing was removed.' }); return false; }
          setItems([]); void refreshRecents();
          toast({ tone: 'success', title: `Deleted ${r.data} conversation${r.data === 1 ? '' : 's'}` });
          return true;
        }} />
    </div>
  );
}
