import { HardDrive } from 'lucide-react';
import { Fact, Meter, Notice, PageTitle, Panel } from '../components/common/ui.tsx';
import { bytes, percent, rate } from '../lib/format.ts';
import type { PageProps } from './index.ts';

export function StoragePage({ snapshot }: PageProps) {
  if (!snapshot) return <Notice>Waiting for the first values …</Notice>;
  return (
    <div className="space-y-6">
      <PageTitle icon={HardDrive} title="Storage" about="Every mounted disk, and how busy the disks are" />
      <div className="grid gap-4 sm:grid-cols-2">
        <Fact label="Read now" note="all disks together">{rate(snapshot.disk_read)}</Fact>
        <Fact label="Written now" note="all disks together">{rate(snapshot.disk_write)}</Fact>
      </div>
      {snapshot.disks.map((disk) => (
        <Panel key={disk.device} title={disk.mount} about={[disk.device, disk.filesystem].filter(Boolean).join(' · ')} side={<span className="text-2xl font-semibold">{percent(disk.percent)}</span>}>
          <Meter value={disk.percent} label={`Space in use on ${disk.mount}`} />
          <p className="mt-3 text-sm text-slate-400">{bytes(disk.used)} of {bytes(disk.total)} in use, {bytes(disk.free)} free</p>
        </Panel>
      ))}
      {!snapshot.disks.length && <Notice>No disk could be read.</Notice>}
    </div>
  );
}
