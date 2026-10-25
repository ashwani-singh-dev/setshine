import { Icon, type IconName } from '../ds';
import { call } from '../api';
import { setState, toastError, updateSettings } from '../store';

interface Starter { title: string; description: string; mode: 'tutor' | 'technical' | 'deep' | 'brainstorm'; prompt: string; complete: boolean; icon: IconName }

// Starters either ask a complete question or prefill the composer for you to finish.
const STARTERS: Starter[] = [
  { title: 'Explain like a tutor', description: 'Pick a concept; Setshine teaches it step by step and checks in.', mode: 'tutor', prompt: 'Teach me, step by step: ', complete: false, icon: 'tutor' },
  { title: 'Quiz me on…', description: 'Short questions, one at a time, with feedback.', mode: 'tutor', prompt: 'Quiz me, one question at a time, on ', complete: false, icon: 'tutor' },
  { title: 'Learn programming fundamentals', description: 'Variables to functions to data structures, at your pace.', mode: 'tutor', prompt: 'I want to learn programming fundamentals. Find out what I already know with a couple of questions, then start teaching.', complete: true, icon: 'tutor' },
  { title: 'Understand a maths idea', description: 'Intuition first, then the formal version.', mode: 'tutor', prompt: 'Help me understand this maths idea, intuition first: ', complete: false, icon: 'tutor' },
  { title: 'How does AI actually work?', description: 'From tokens to training, without hype.', mode: 'tutor', prompt: 'Explain how large language models work, starting from the basics, and check my understanding as we go.', complete: true, icon: 'tutor' },
  { title: 'Walk me through a technical design', description: 'Trade-offs, failure modes and what to build first.', mode: 'technical', prompt: 'Walk me through the design of ', complete: false, icon: 'technical' },
  { title: 'Think through a decision', description: 'Options, assumptions, the strongest counterargument.', mode: 'deep', prompt: 'Help me think through a decision: ', complete: false, icon: 'deep' },
  { title: 'Brainstorm a business idea', description: 'Many angles quickly, then narrow down.', mode: 'brainstorm', prompt: 'Let’s brainstorm a business idea around ', complete: false, icon: 'brainstorm' },
];

export function ExploreScreen() {
  const start = async (s: Starter) => {
    const r = await call('new_conversation');
    if (!r.ok) { toastError(r.error); return; }
    if (!(await updateSettings({ conversation: { mode: s.mode } }))) return;
    setState({ nav: 'voice' });
    if (s.complete) {
      const sent = await call('send_text', s.prompt);
      if (!sent.ok) toastError(sent.error);
    } else {
      setState({ draft: s.prompt });
    }
  };
  return (
    <div className="page">
      <div className="page-inner">
        <h1 className="title">Explore</h1>
        <p className="page-sub">Guided ways to learn and think something through. Each one opens a new conversation in the right mode.</p>
        <div className="list">
          {STARTERS.map(s => (
            <div key={s.title} className="list-row is-button" role="button" tabIndex={0} onClick={() => start(s)}
              onKeyDown={e => { if (e.key === 'Enter') void start(s); }}>
              <Icon name={s.icon} size={16} />
              <div className="list-main">
                <span className="list-title">{s.title}</span>
                <span className="list-sub">{s.description}</span>
              </div>
              <Icon name="chevron-right" size={14} />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
