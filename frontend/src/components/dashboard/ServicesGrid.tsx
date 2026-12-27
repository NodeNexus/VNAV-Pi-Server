import { ExternalLink } from 'lucide-react';
import { linkOf } from '../../lib/format.ts';
import type { Service } from '../../lib/types.ts';
import { Empty, Panel, ServiceState } from '../common/ui.tsx';

export function ServicesGrid({ services }: { services: Service[] | null }) {
  return (
    <Panel title="Services" side={<a href="#/services" className="text-sm font-medium text-cyan-300 hover:text-cyan-200">Manage</a>}>
      {services?.length ? (
        <ul className="grid gap-3 sm:grid-cols-2">
          {services.map((service) => {
            const link = linkOf(service, location);
            return (
              <li key={service.id} className="flex items-center justify-between gap-3 rounded-xl border border-brand-border bg-brand-base p-3.5">
                <div className="min-w-0">
                  <div className="truncate text-sm font-semibold">{service.name}</div>
                  <ServiceState status={service.status} />
                </div>
                {link && <a href={link} target="_blank" rel="noopener noreferrer" aria-label={`Open ${service.name}`} className="rounded-lg p-2 text-cyan-300 hover:bg-slate-800"><ExternalLink className="size-4" /></a>}
              </li>
            );
          })}
        </ul>
      ) : <Empty>{services ? 'No services in the list yet.' : 'Loading …'}</Empty>}
    </Panel>
  );
}
