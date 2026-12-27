import { Box, Cpu, FolderOpen, HardDrive, Layers, LayoutDashboard, type LucideIcon, Network, ScrollText, Settings, SquareTerminal } from 'lucide-react';
import type { ComponentType } from 'react';
import type { Snapshot } from '../lib/types.ts';
import { ContainersPage } from './ContainersPage.tsx';
import { FileManagerPage } from './FileManagerPage.tsx';
import { LogsPage } from './LogsPage.tsx';
import { NetworkPage } from './NetworkPage.tsx';
import { OverviewPage } from './OverviewPage.tsx';
import { ServicesPage } from './ServicesPage.tsx';
import { SettingsPage } from './SettingsPage.tsx';
import { StoragePage } from './StoragePage.tsx';
import { SystemPage } from './SystemPage.tsx';
import { TerminalPage } from './TerminalPage.tsx';

export interface PageProps {
  snapshot: Snapshot | null;
}

export interface Page {
  id: string;
  title: string;
  icon: LucideIcon;
  show: ComponentType<PageProps>;
}

export const PAGES: readonly [Page, ...Page[]] = [
  { id: 'overview', title: 'Overview', icon: LayoutDashboard, show: OverviewPage },
  { id: 'system', title: 'System', icon: Cpu, show: SystemPage },
  { id: 'services', title: 'Services', icon: Layers, show: ServicesPage },
  { id: 'containers', title: 'Containers', icon: Box, show: ContainersPage },
  { id: 'storage', title: 'Storage', icon: HardDrive, show: StoragePage },
  { id: 'network', title: 'Network', icon: Network, show: NetworkPage },
  { id: 'logs', title: 'Events', icon: ScrollText, show: LogsPage },
  { id: 'terminal', title: 'Commands', icon: SquareTerminal, show: TerminalPage },
  { id: 'files', title: 'Files', icon: FolderOpen, show: FileManagerPage },
  { id: 'settings', title: 'Settings', icon: Settings, show: SettingsPage },
];
