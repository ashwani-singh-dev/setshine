// The bridge to the Python backend.
//
// Calls go through pywebview's in-process JS API (no HTTP server, no network).
// Every Python method returns { ok, data } or { ok: false, error }, so failures
// arrive as values with user-facing copy rather than as thrown internals.

export interface ErrorPayload {
  code: string;
  title: string;
  reason?: string | null;
  action?: string | null;
  actionId?: string | null;
  retryable?: boolean;
}

export type Result<T> = { ok: true; data: T } | { ok: false; error: ErrorPayload };

export interface BackendEvent {
  type: string;
  payload: Record<string, any>;
}

type Api = Record<string, (...args: unknown[]) => Promise<Result<unknown>>>;

declare global {
  interface Window {
    pywebview?: { api: Api };
    __setshine?: { receive: (events: BackendEvent[]) => void };
  }
}

const listeners = new Set<(e: BackendEvent) => void>();

window.__setshine = {
  receive(events) {
    for (const e of events) for (const fn of listeners) fn(e);
  },
};

export function onBackendEvent(fn: (e: BackendEvent) => void): () => void {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

// pywebview creates an empty `api` object first and adds the methods later,
// then fires `pywebviewready`; only a real method means the bridge is usable.
export const hasBackend = () => typeof window.pywebview?.api?.bootstrap === 'function';

let readyPromise: Promise<void> | null = null;
export function backendReady(): Promise<void> {
  if (!readyPromise) {
    readyPromise = new Promise(resolve => {
      if (hasBackend()) return resolve();
      window.addEventListener('pywebviewready', () => resolve(), { once: true });
    });
  }
  return readyPromise;
}

export async function call<T = unknown>(method: string, ...args: unknown[]): Promise<Result<T>> {
  await backendReady();
  const fn = window.pywebview?.api?.[method];
  if (!fn) {
    return { ok: false, error: { code: 'bridge_missing', title: 'Setshine’s engine isn’t connected.', action: 'Restart Setshine.' } };
  }
  try {
    return (await fn(...args)) as Result<T>;
  } catch {
    return { ok: false, error: { code: 'bridge_failed', title: 'That didn’t go through.', reason: 'The app’s engine didn’t respond.', action: 'Try again.' } };
  }
}

/** Call and return data, or throw the error payload (for code paths that show it inline). */
export async function request<T = unknown>(method: string, ...args: unknown[]): Promise<T> {
  const r = await call<T>(method, ...args);
  if (!r.ok) throw r.error;
  return r.data;
}
