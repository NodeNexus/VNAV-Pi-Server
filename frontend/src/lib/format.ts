const UNITS = ['B', 'KB', 'MB', 'GB', 'TB', 'PB'];
/** For values that this machine does not tell. */
export const NONE = '–';

/** 1536 → "1.5 KB". Counts in steps of 1024, like the tools on a Raspberry Pi do. */
export function bytes(value: number | null | undefined): string {
  if (value == null) return NONE;
  let step = 0;
  while (value >= 1023.5 && step < UNITS.length - 1) {
    value /= 1024;
    step++;
  }
  return `${step === 0 || value >= 99.95 ? Math.round(value) : value.toFixed(1)} ${UNITS[step]}`;
}

export const rate = (value: number | null | undefined) => (value == null ? NONE : `${bytes(value)}/s`);
export const percent = (value: number | null | undefined) => (value == null ? NONE : `${value.toFixed(value < 10 ? 1 : 0)} %`);
export const degrees = (value: number | null | undefined) => (value == null ? NONE : `${value.toFixed(1)} °C`);

/** 93780 → "1 day 2 h". Two parts are enough. */
export function duration(seconds: number): string {
  const minutes = Math.floor(seconds / 60), hours = Math.floor(minutes / 60), days = Math.floor(hours / 24);
  if (days) return `${days} ${days === 1 ? 'day' : 'days'} ${hours % 24} h`;
  if (hours) return `${hours} h ${minutes % 60} min`;
  return minutes ? `${minutes} min` : `${Math.floor(seconds)} s`;
}

export function ago(time: number, now = Date.now() / 1000): string {
  const seconds = Math.max(0, now - time);
  if (seconds < 45) return 'just now';
  if (seconds < 90 * 60) return `${Math.round(seconds / 60)} min ago`;
  if (seconds < 36 * 3600) return `${Math.round(seconds / 3600)} h ago`;
  return `${Math.round(seconds / 86400)} days ago`;
}

export const clock = (time: number, seconds = false) =>
  new Date(time * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', ...(seconds && { second: '2-digit' }), hour12: false });
/** "Dec 18, 04:06". Another year than this one is named. */
export function dateAndTime(time: number, seconds = false): string {
  const date = new Date(time * 1000), other = date.getFullYear() !== new Date().getFullYear();
  return `${date.toLocaleDateString([], { day: 'numeric', month: 'short', ...(other && { year: 'numeric' }) })}, ${clock(time, seconds)}`;
}

/** Round values for an axis from 0 to at least `max`, with about `count` steps. `unit` is 1024 for bytes. */
export function ticks(max: number, count = 4, unit = 1): number[] {
  if (max <= 0) max = 1;
  const scale = unit > 1 && max >= unit ? unit ** Math.floor(Math.log(max) / Math.log(unit)) : 1;
  const rough = max / scale / count;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 2.5, 5, 10].map((n) => n * power).find((n) => n >= rough * 0.999)!;
  const steps = Math.max(1, Math.ceil(max / scale / step - 1e-6));
  return Array.from({ length: steps + 1 }, (_, i) => Number((i * step).toPrecision(12)) * scale);
}

/** Full minutes or hours for the time axis, in local time. */
export function timeTicks(from: number, to: number): number[] {
  const step = to - from > 4 * 3600 ? 6 * 3600 : to - from > 1800 ? 900 : 300;
  const shift = new Date(to * 1000).getTimezoneOffset() * 60;
  const found = [];
  for (let time = Math.ceil((from - shift) / step) * step + shift; time <= to; time += step) found.push(time);
  return found;
}

/** 255.255.255.0 → 24 */
export const prefix = (netmask: string) => netmask.split('.').reduce((bits, part) => bits + Number(part).toString(2).replaceAll('0', '').length, 0);

/** Where a service can be opened, or null. "auto" is this page's own computer with the port of the service. */
export function linkOf(service: { link: string; host: string; port: number; check: string }, page: { hostname: string }): string | null {
  if (service.link === 'none') return null;
  if (service.link !== 'auto') return service.link;
  const here = ['127.0.0.1', '::1', 'localhost'].includes(service.host);
  const host = here ? page.hostname : service.host;
  return `${service.check === 'https' ? 'https' : 'http'}://${host.includes(':') && !host.startsWith('[') ? `[${host}]` : host}:${service.port}`;
}
