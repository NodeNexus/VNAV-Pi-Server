/** Answers like the server, with made-up values. Only the demo contains this file: npm run demo */
import type { Command, Container, FileItem, LogEvent, Point, Range, Service, ServiceEntry, Snapshot } from './types.ts';

const GB = 1024 ** 3, MB = 1024 ** 2;
const now = () => Date.now() / 1000;
const START = now(), BOOT = START - 9.3 * 86_400;

/** Smooth ups and downs between 0 and 1. The same time always gives the same value, so past and present fit together. */
function wave(time: number, seed: number): number {
  const part = (length: number, shift: number) => Math.sin((time / length) * 2 * Math.PI + shift * seed);
  return 0.5 + (part(7200, 1) + part(1130, 2.3) + part(211, 3.7) + part(37, 5.1)) / 8;
}
/** Short bursts, like a backup or somebody who watches a film. */
const burst = (time: number, seed: number) => Math.max(0, wave(time, seed) - 0.62) * 9;

function values(time: number): Point {
  const cpu = 6 + 22 * wave(time, 3) + 9 * burst(time, 11);
  return {
    time,
    cpu: Math.min(97, cpu),
    memory: 37 + 7 * wave(time, 5),
    temperature: 43 + cpu * 0.24 + 2 * wave(time, 7),
    disk_read: 9_000 * wave(time, 13) + 3_600_000 * burst(time, 11),
    disk_write: 38_000 + 90_000 * wave(time, 17) + 900_000 * burst(time, 19),
    download: 21_000 + 60_000 * wave(time, 23) + 2_900_000 * burst(time, 29),
    upload: 12_000 + 30_000 * wave(time, 31) + 700_000 * burst(time, 37),
  };
}

const RANGES: Record<Range, [length: number, step: number]> = { '15m': [900, 5], '1h': [3600, 15], '24h': [86_400, 300] };
function history(range: Range) {
  const [length, step] = RANGES[range], end = Math.floor(now() / step) * step;
  const points = Array.from({ length: length / step }, (_, i) => values(end - length + (i + 1) * step));
  return { range, step_seconds: step, length_seconds: length, points };
}

const service = (id: string, name: string, category: string, description: string, port: number, rest: Partial<Service> = {}): Service => ({
  id, name, category, description, port, check: 'http', host: '127.0.0.1', path: '/', link: 'none', status: 'running', response_ms: 3 + (port % 17), checked: now(), ...rest,
});
let services: Service[] = [
  service('grafana', 'Grafana', 'Monitoring', 'Charts and dashboards', 3000),
  service('uptime-kuma', 'Uptime Kuma', 'Monitoring', 'Watches websites and services', 3001),
  service('home-assistant', 'Home Assistant', 'Automation', 'Controls the smart home', 8123),
  service('node-red', 'Node-RED', 'Automation', 'Connects devices with flows', 1880),
  service('postgresql', 'PostgreSQL', 'Database', 'Relational database', 5432, { check: 'tcp' }),
  service('jellyfin', 'Jellyfin', 'Media', 'Films, series and music', 8096, { status: 'stopped', response_ms: null }),
];
const FOUND: ServiceEntry[] = [
  { id: 'pi-hole', name: 'Pi-hole', category: 'Network', description: 'Blocks advertising for the whole network', port: 80, check: 'http', host: '127.0.0.1', path: '/admin/', link: 'none' },
];

const container = (id: string, name: string, image: string, ports: string[], memory: number, state = 'running'): Container => ({
  id, name, image, ports, state, status: state === 'running' ? 'Up 9 days' : 'Exited (0) 22 minutes ago', created: BOOT,
  cpu_percent: state === 'running' ? 0 : null, memory_used: state === 'running' ? memory * MB : null, memory_limit: 8 * GB,
});
const containers = [
  container('3f1a09c2b7de', 'grafana', 'grafana/grafana:latest', ['3000 → 3000/tcp'], 118),
  container('91c7e4408a1b', 'home-assistant', 'ghcr.io/home-assistant/home-assistant:stable', ['8123/tcp'], 412),
  container('c02d5be17f63', 'node-red', 'nodered/node-red:latest', ['1880 → 1880/tcp'], 96),
  container('7be90d3c5512', 'postgres', 'postgres:17-alpine', ['5432/tcp'], 61),
  container('e58a1f0647cc', 'uptime-kuma', 'louislam/uptime-kuma:1', ['3001 → 3001/tcp'], 104),
  container('0d44c6b2e9f8', 'jellyfin', 'jellyfin/jellyfin:latest', ['8096 → 8096/tcp'], 380, 'exited'),
];

let number = 1;
const events: LogEvent[] = [];
function add(severity: LogEvent['severity'], source: string, message: string, time = now()) {
  events.unshift({ id: number++, time, severity, source, message });
}
add('INFO', 'dashboard', 'The dashboard has started', START - 5400);
add('INFO', 'services', 'First start: found Grafana, Uptime Kuma, Home Assistant, Node-RED, PostgreSQL, Jellyfin', START - 5398);
add('WARN', 'temperature', 'The processor is at 81 °C. A Raspberry Pi slows down from 80 °C.', START - 3100);
add('INFO', 'temperature', 'The processor has cooled down to 74 °C.', START - 2650);
add('INFO', 'docker', 'jellyfin: running → Exited (0) 1 second ago', START - 1300);
add('WARN', 'services', 'Jellyfin does not answer', START - 1290);

let interval = 2;
function snapshot(): Snapshot {
  const time = now(), at = values(time);
  const memory = 8 * GB, used = (memory * at.memory!) / 100;
  return {
    time, name: 'demo-pi', model: 'Raspberry Pi 5 Model B Rev 1.0', os: 'Debian GNU/Linux 13 (trixie)', kernel: '6.12.47+rpt-rpi-2712', architecture: 'aarch64',
    uptime_seconds: time - BOOT,
    cpu: { percent: at.cpu!, cores: [1, 2, 3, 4].map((n) => Math.min(100, at.cpu! * (0.6 + 0.8 * wave(time, 40 + n)))), physical_cores: 4, frequency_mhz: at.cpu! > 25 ? 2400 : 1500, load: [at.cpu! / 24, at.cpu! / 27, 0.62] },
    memory: { total: memory, used, available: memory - used, percent: at.memory!, cached: 3.1 * GB, swap_total: 0.5 * GB, swap_used: 0, swap_percent: 0 },
    temperature: { celsius: at.temperature!, status: at.temperature! >= 80 ? 'hot' : at.temperature! >= 70 ? 'warm' : 'normal', sensor: 'cpu_thermal' },
    fan_rpm: at.temperature! > 50 ? 2210 : 0,
    power: { now: [], since_start: [] },
    disks: [
      { mount: '/', device: '/dev/nvme0n1p2', filesystem: 'ext4', total: 234 * GB, used: 71 * GB, free: 151 * GB, percent: 32 },
      { mount: '/boot/firmware', device: '/dev/nvme0n1p1', filesystem: 'vfat', total: 510 * MB, used: 74 * MB, free: 436 * MB, percent: 14.5 },
      { mount: '/mnt/films', device: '/dev/sda1', filesystem: 'ext4', total: 1832 * GB, used: 1565 * GB, free: 174 * GB, percent: 90 },
    ],
    disk_read: at.disk_read, disk_write: at.disk_write,
    network: {
      download: at.download, upload: at.upload, local_ip: '192.168.1.20', gateway: '192.168.1.1', tailscale_ip: '100.64.0.20', cloudflare_tunnel: false,
      interfaces: [
        { name: 'eth0', ip: '192.168.1.20', netmask: '255.255.255.0', mac: 'd8:3a:dd:00:00:01', up: true, speed_mbps: 1000, physical: true, received: 412 * GB, sent: 96 * GB, download: at.download, upload: at.upload },
        { name: 'wlan0', ip: null, netmask: null, mac: 'd8:3a:dd:00:00:02', up: false, speed_mbps: null, physical: true, received: 0, sent: 0, download: 0, upload: 0 },
        { name: 'tailscale0', ip: '100.64.0.20', netmask: '255.255.255.255', mac: null, up: true, speed_mbps: null, physical: false, received: 3.2 * GB, sent: 1.1 * GB, download: 900, upload: 420 },
        { name: 'lo', ip: '127.0.0.1', netmask: '255.0.0.0', mac: null, up: true, speed_mbps: null, physical: false, received: 18 * GB, sent: 18 * GB, download: 5200, upload: 5200 },
      ],
    },
    services: { running: services.filter((one) => one.status === 'running').length, total: services.length },
    containers: { running: containers.filter((one) => one.state === 'running').length, total: containers.length },
  };
}

const COMMANDS: [Command, () => string][] = [
  [{ id: 'uname', label: 'Kernel', group: 'System', line: 'uname -a', installed: true }, () => 'Linux demo-pi 6.12.47+rpt-rpi-2712 #1 SMP PREEMPT Debian aarch64 GNU/Linux'],
  [{ id: 'uptime', label: 'Uptime and load', group: 'System', line: 'uptime', installed: true }, () => ` ${new Date().toLocaleTimeString([], { hour12: false })} up 9 days,  load average: ${snapshot().cpu.load!.map((n) => n.toFixed(2)).join(', ')}`],
  [{ id: 'temperature', label: 'Temperature', group: 'Raspberry Pi', line: 'vcgencmd measure_temp', installed: true }, () => `temp=${snapshot().temperature!.celsius.toFixed(1)}'C`],
  [{ id: 'throttled', label: 'Power and throttling', group: 'Raspberry Pi', line: 'vcgencmd get_throttled', installed: true }, () => 'throttled=0x0'],
  [{ id: 'df', label: 'Free space', group: 'Disks', line: 'df -h -x tmpfs -x devtmpfs -x overlay', installed: true }, () => 'Filesystem      Size  Used Avail Use% Mounted on\n/dev/nvme0n1p2  234G   71G  151G  32% /\n/dev/nvme0n1p1  510M   74M  436M  15% /boot/firmware\n/dev/sda1       1.8T  1.6T  174G  90% /mnt/films'],
  [{ id: 'tailscale', label: 'Tailscale', group: 'Network', line: 'tailscale status', installed: true }, () => '100.64.0.20  demo-pi   you@  linux    -\n100.64.0.21  phone     you@  android  active'],
];

const FILES: Record<string, string | null> = {
  'Backups': null, 'Backups/README.txt': 'A backup is made every night at 3.\nThe last seven are kept.\n',
  'compose.yml': 'services:\n  grafana:\n    image: grafana/grafana:latest\n    ports: ["3000:3000"]\n    restart: unless-stopped\n',
  'shopping.md': '# Shopping list\n\n- USB cable\n- a bigger disk for the films\n',
};
function folder(path: string) {
  const inside = path ? `${path}/` : '';
  const items: FileItem[] = Object.entries(FILES).filter(([name]) => name.startsWith(inside) && !name.slice(inside.length).includes('/'))
    .map(([name, text]) => ({ name: name.slice(inside.length), path: name, kind: text === null ? 'folder' : 'file', size: text === null ? null : text.length, changed: START - 86_400 * (name.length % 9) }));
  return { root: 'shared', path, items, more: 0 };
}

const json = (value: unknown, status = 200) => new Response(status === 204 ? null : JSON.stringify(value), { status });
const DONE = { start: 'started', stop: 'stopped', restart: 'restarted' };

export async function answer(address: string, { method, body }: { method: string; body?: string | undefined }): Promise<Response> {
  await new Promise((done) => setTimeout(done, 80));
  const [path = '', query] = address.split('?'), ask = new URLSearchParams(query), [what, id = '', action] = path.split('/').map(decodeURIComponent);
  const asked = `${method} ${what}`;

  if (asked === 'GET key') return json(null, 204);
  if (asked === 'GET summary') return json(snapshot());
  if (asked === 'GET history') return json(history((ask.get('range') ?? '15m') as Range));
  if (asked === 'GET events') {
    const [severity, source, search] = [ask.get('severity'), ask.get('source'), ask.get('search')?.toLowerCase()];
    const found = events.filter((one) => (!severity || one.severity === severity) && (!source || one.source === source) && (!search || one.message.toLowerCase().includes(search)));
    return json({ events: found.slice(0, Number(ask.get('limit') ?? 50)), sources: [...new Set(events.map((one) => one.source))].sort() });
  }
  if (what === 'services') {
    if (id === 'found') return json(FOUND.filter((one) => !services.some((other) => other.id === one.id)));
    if (method === 'PUT') {
      services = (JSON.parse(body!) as ServiceEntry[]).map((entry) => ({ ...service(entry.id, entry.name, entry.category, entry.description, entry.port), ...services.find((one) => one.id === entry.id), ...entry }));
      add('INFO', 'services', `The list of services was changed (${services.length} entries)`);
    }
    services = services.map((one) => ({ ...one, checked: now() }));
    return json(services);
  }
  if (what === 'containers') {
    const one = containers.find((other) => other.id === id);
    if (!one) return json({ available: true, problem: null, containers: containers.map((c, i) => (c.state === 'running' ? { ...c, cpu_percent: 0.3 + 4 * wave(now(), 60 + i) } : c)) });
    if (action === 'logs') return new Response(`${new Date(BOOT * 1000).toISOString()} ${one.name} is starting\n${new Date(BOOT * 1000 + 2100).toISOString()} ${one.name} is ready\n`);
    const running = action !== 'stop', message = `${one.name} was ${DONE[action as keyof typeof DONE]}`;
    Object.assign(one, { state: running ? 'running' : 'exited', status: running ? 'Up a moment' : 'Exited (0) a moment ago', cpu_percent: running ? 0 : null, memory_used: running ? 90 * MB : null });
    services = services.map((other) => (other.id.startsWith(one.name) ? { ...other, status: running ? 'running' : 'stopped', response_ms: running ? 9 : null } : other));
    add('INFO', 'dashboard', `${message} from this page`);
    return json({ message });
  }
  if (what === 'commands') {
    if (method === 'GET') return json(COMMANDS.map(([command]) => command));
    const [command, output] = COMMANDS.find(([one]) => one.id === id)!;
    return json({ line: command.line, output: output(), errors: '', exit_code: 0, seconds: 0.01 });
  }
  if (what === 'files') {
    const file = ask.get('path') ?? '', text = FILES[file];
    if (!id) return json(folder(file));
    if (id === 'download') return new Response(text);
    return json({ name: file.split('/').at(-1), path: file, size: text?.length ?? 0, text, cut: false });
  }
  if (what === 'settings') {
    if (method === 'PUT') interval = (JSON.parse(body!) as { sampling_interval: number }).sampling_interval;
    return json({ version: 'demo', name: 'demo-pi', sampling_interval: interval, shortest: 1, longest: 10, key_set: true, files_shared: true });
  }
  return json({ detail: 'The demo does not know this.' }, 404);
}

export function live(onSnapshot: (snapshot: Snapshot) => void): () => void {
  let timer = 0;
  const next = () => {
    onSnapshot(snapshot());
    timer = window.setTimeout(next, interval * 1000);
  };
  next();
  return () => clearTimeout(timer);
}
