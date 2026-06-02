import { motion } from 'framer-motion';
import { Server } from 'lucide-react';
import { useDashboardStore } from '../stores/dashboardStore';
import { pct, statusColor } from '../utils/format';

export default function ChamberList() {
  const chambers = useDashboardStore((state) => state.chambers);
  const selectedChamberId = useDashboardStore((state) => state.selectedChamberId);
  const selectChamber = useDashboardStore((state) => state.selectChamber);
  const items = Object.values(chambers);

  return (
    <aside className="panel rounded-lg p-4">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold text-white">Chamber List</h2>
          <p className="text-xs text-slate-500">FAB module health matrix</p>
        </div>
        <Server className="h-5 w-5 text-cyan" />
      </div>
      <div className="space-y-2">
        {items.map((chamber) => {
          const active = selectedChamberId === chamber.chamber_id;
          const color = statusColor[chamber.status] || statusColor.normal;
          return (
            <button
              key={chamber.chamber_id}
              onClick={() => selectChamber(chamber.chamber_id)}
              className={`w-full rounded-md border px-3 py-3 text-left transition ${
                active ? 'border-cyan/70 bg-cyan/10 shadow-glow' : 'border-slate-700/70 bg-slate-950/40 hover:border-cyan/40'
              }`}
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <motion.span
                    animate={{ opacity: [0.45, 1, 0.45] }}
                    transition={{ duration: 2, repeat: Infinity }}
                    className="h-3 w-3 rounded-full"
                    style={{ backgroundColor: color, boxShadow: `0 0 18px ${color}` }}
                  />
                  <span className="font-mono text-sm font-semibold text-white">{chamber.chamber_id}</span>
                </div>
                <span className="rounded border border-slate-700 px-2 py-0.5 text-[10px] uppercase text-slate-300">{chamber.status}</span>
              </div>
              <div className="mt-3 grid grid-cols-3 gap-2 text-xs">
                <Metric label="Defect" value={pct(chamber.defect_rate)} />
                <Metric label="Top" value={chamber.top_defect || 'none'} />
                <Metric label="PM" value={chamber.lots_since_pm} />
              </div>
            </button>
          );
        })}
      </div>
    </aside>
  );
}

function Metric({ label, value }) {
  return (
    <div className="min-w-0">
      <div className="text-[10px] uppercase text-slate-500">{label}</div>
      <div className="truncate font-mono text-slate-200">{value}</div>
    </div>
  );
}
