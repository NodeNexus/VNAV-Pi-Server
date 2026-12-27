import type { Command, CommandResult, Containers, Folder, HistoryData, LogEvent, Preview, Range, ServerSettings, Service, ServiceEntry, Severity, Snapshot } from './types.ts';

export type LiveState = 'connecting' | 'live' | 'offline';
/** The demo answers in the browser, so that the page can be tried without a Raspberry Pi. */
export const DEMO = import.meta.env.MODE === 'demo';
const demo = DEMO ? import('./demo.ts') : null;

export class ApiError extends Error {
  readonly status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

let adminKey = '';
let onRefused = () => {};
export function rememberKey(key: string, refused: () => void) {
  adminKey = key;
  onRefused = refused;
}

function reason(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown })?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail) && detail[0]?.msg) return `${detail[0].loc?.at(-1) ?? 'Input'}: ${detail[0].msg}`;
  return `The server answered with error ${status}.`;
}

async function send(method: string, path: string, body?: unknown, key = adminKey): Promise<Response> {
  const headers: Record<string, string> = {};
  if (key) headers['X-API-Key'] = key;
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  let answer: Response;
  try {
    const options = { method, headers, body: body === undefined ? undefined : JSON.stringify(body) };
    answer = await (demo ? (await demo).answer(path, options) : fetch(`api/${path}`, options));
  } catch {
    throw new ApiError(0, 'The server cannot be reached.');
  }
  if (!answer.ok) {
    if (answer.status === 401 && key && key === adminKey) onRefused();
    throw new ApiError(answer.status, reason(await answer.json().catch(() => null), answer.status));
  }
  return answer;
}

const get = async <T>(path: string) => (await send('GET', path)).json() as Promise<T>;
const post = async <T>(path: string) => (await send('POST', path)).json() as Promise<T>;
const put = async <T>(path: string, body: unknown) => (await send('PUT', path, body)).json() as Promise<T>;
const query = (values: Record<string, string | number | undefined>) =>
  new URLSearchParams(Object.entries(values).filter(([, value]) => value !== undefined && value !== '').map(([name, value]) => [name, String(value)])).toString();

export const api = {
  checkKey: async (key: string) => void (await send('GET', 'key', undefined, key)),
  summary: () => get<Snapshot>('summary'),
  history: (range: Range) => get<HistoryData>(`history?${query({ range })}`),
  events: (filter: { limit?: number; severity?: Severity | ''; source?: string; search?: string }) => get<{ events: LogEvent[]; sources: string[] }>(`events?${query(filter)}`),
  services: () => get<Service[]>('services'),
  checkServices: () => post<Service[]>('services/check'),
  findServices: () => get<ServiceEntry[]>('services/found'),
  saveServices: (entries: ServiceEntry[]) => put<Service[]>('services', entries),
  containers: () => get<Containers>('containers'),
  containerAction: (id: string, action: 'start' | 'stop' | 'restart') => post<{ message: string }>(`containers/${encodeURIComponent(id)}/${action}`),
  containerLogs: async (id: string, lines = 200) => (await send('GET', `containers/${encodeURIComponent(id)}/logs?${query({ lines })}`)).text(),
  commands: () => get<Command[]>('commands'),
  run: (id: string) => post<CommandResult>(`commands/${encodeURIComponent(id)}`),
  folder: (path: string) => get<Folder>(`files?${query({ path })}`),
  preview: (path: string) => get<Preview>(`files/preview?${query({ path })}`),
  download: async (path: string) => (await send('GET', `files/download?${query({ path })}`)).blob(),
  settings: () => get<ServerSettings>('settings'),
  saveSettings: (sampling_interval: number) => put<ServerSettings>('settings', { sampling_interval }),
};

const SILENCE = 35_000; // the slowest measurement comes every 10 seconds

/** Calls back with every new measurement. Asks again and again while the live connection does not work. */
export function openLive(onSnapshot: (snapshot: Snapshot) => void, onState: (state: LiveState) => void): () => void {
  let closed = false, socket: WebSocket | null = null, wait = 1000, retry = 0, silence = 0;

  if (demo) {
    let stop = () => {};
    void demo.then((server) => {
      if (closed) return;
      onState('live');
      stop = server.live(onSnapshot);
    });
    return () => {
      closed = true;
      stop();
    };
  }

  const received = (snapshot: Snapshot) => {
    if (closed) return;
    onSnapshot(snapshot);
    onState('live');
  };
  const connect = () => {
    const address = new URL('ws/telemetry', document.baseURI);
    address.protocol = address.protocol === 'https:' ? 'wss:' : 'ws:';
    socket = new WebSocket(address);
    const watch = () => {
      clearTimeout(silence);
      silence = window.setTimeout(() => socket?.close(), SILENCE);
    };
    watch();
    socket.onmessage = (message) => {
      wait = 1000;
      watch();
      received(JSON.parse(message.data) as Snapshot);
    };
    socket.onclose = () => {
      clearTimeout(silence);
      if (closed) return;
      api.summary().then(received, () => !closed && onState('offline'));
      retry = window.setTimeout(connect, wait);
      wait = Math.min(wait * 2, 8000);
    };
  };
  connect();
  return () => {
    closed = true;
    clearTimeout(retry);
    clearTimeout(silence);
    socket?.close();
  };
}
