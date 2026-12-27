/** What the server sends. null means: this machine does not tell. */
export interface Cpu {
  percent: number;
  cores: number[];
  physical_cores: number | null;
  frequency_mhz: number | null;
  load: [number, number, number] | null;
}

export interface Memory {
  total: number;
  used: number;
  available: number;
  percent: number;
  cached: number | null;
  swap_total: number;
  swap_used: number;
  swap_percent: number;
}

export interface Temperature {
  celsius: number;
  status: 'normal' | 'warm' | 'hot';
  sensor: string;
}

export interface Disk {
  mount: string;
  device: string;
  filesystem: string;
  total: number;
  used: number;
  free: number;
  percent: number;
}

export interface NetworkInterface {
  name: string;
  ip: string | null;
  netmask: string | null;
  mac: string | null;
  up: boolean;
  speed_mbps: number | null;
  physical: boolean;
  received: number;
  sent: number;
  download: number | null;
  upload: number | null;
}

export interface Count {
  running: number;
  total: number;
}

export interface Snapshot {
  time: number;
  name: string;
  model: string | null;
  os: string;
  kernel: string;
  architecture: string;
  uptime_seconds: number;
  cpu: Cpu;
  memory: Memory;
  temperature: Temperature | null;
  fan_rpm: number | null;
  power: { now: string[]; since_start: string[] } | null;
  disks: Disk[];
  disk_read: number | null;
  disk_write: number | null;
  network: {
    download: number | null;
    upload: number | null;
    local_ip: string | null;
    gateway: string | null;
    tailscale_ip: string | null;
    cloudflare_tunnel: boolean;
    interfaces: NetworkInterface[];
  };
  services: Count;
  containers: Count | null;
}

export type Measure = 'cpu' | 'memory' | 'temperature' | 'disk_read' | 'disk_write' | 'download' | 'upload';
export type Point = { time: number } & Record<Measure, number | null>;
export type Range = '15m' | '1h' | '24h';

export interface HistoryData {
  range: Range;
  step_seconds: number;
  length_seconds: number;
  points: Point[];
}

export interface ServiceEntry {
  id: string;
  name: string;
  description: string;
  category: string;
  check: 'http' | 'https' | 'tcp';
  host: string;
  port: number;
  path: string;
  /** "auto", "none" or a web address */
  link: string;
}

export interface Service extends ServiceEntry {
  status: 'running' | 'unhealthy' | 'stopped' | 'unknown';
  response_ms: number | null;
  checked: number | null;
}

export interface Container {
  id: string;
  name: string;
  image: string;
  state: string;
  status: string;
  created: number;
  ports: string[];
  cpu_percent: number | null;
  memory_used: number | null;
  memory_limit: number | null;
}

export interface Containers {
  available: boolean;
  problem: string | null;
  containers: Container[];
}

export type Severity = 'INFO' | 'WARN' | 'ERROR';

export interface LogEvent {
  id: number;
  time: number;
  severity: Severity;
  source: string;
  message: string;
}

export interface Command {
  id: string;
  label: string;
  group: string;
  line: string;
  installed: boolean;
}

export interface CommandResult {
  line: string;
  output: string;
  errors: string;
  exit_code: number;
  seconds: number;
}

export interface FileItem {
  name: string;
  path: string | null;
  kind: 'folder' | 'file' | 'locked';
  size: number | null;
  changed: number | null;
}

export interface Folder {
  root: string;
  path: string;
  items: FileItem[];
  more: number;
}

export interface Preview {
  name: string;
  path: string;
  size: number;
  text: string | null;
  cut: boolean;
}

export interface ServerSettings {
  version: string;
  name: string;
  sampling_interval: number;
  shortest: number;
  longest: number;
  key_set: boolean;
  files_shared: boolean;
}
