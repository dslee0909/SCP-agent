import { motion } from 'framer-motion';
import { Bot, BrainCircuit, Database, Eye, Gauge, Wrench } from 'lucide-react';
import { useDashboardStore } from '../stores/dashboardStore';

const nodes = [
  { label: 'Sensor Data', icon: Database },
  { label: 'FDC Agent', icon: Gauge },
  { label: 'Vision Agent', icon: Eye },
  { label: 'Orchestrator', icon: BrainCircuit },
  { label: 'Qwen 2.5', icon: Bot },
  { label: 'Maintenance', icon: Wrench },
];

export default function AIDataFlow() {
  const active = useDashboardStore((state) => state.activeFlowStep);
  const loading = useDashboardStore((state) => state.loading.analysis);

  return (
    <section className="panel rounded-lg p-4">
      <div className="mb-5">
        <h2 className="text-lg font-semibold text-white">AI Data Flow</h2>
        <p className="text-xs text-slate-500">Multi-agent reasoning pipeline</p>
      </div>
      <div className="relative">
        <div className="absolute left-[22px] top-6 h-[calc(100%-48px)] w-px bg-slate-800" />
        {loading && (
          <motion.div
            className="absolute left-[19px] top-6 h-3 w-3 rounded-full bg-cyan shadow-glow"
            animate={{ y: [0, 290] }}
            transition={{ duration: 2.4, repeat: Infinity, ease: 'linear' }}
          />
        )}
        <div className="space-y-4">
          {nodes.map((node, index) => {
            const Icon = node.icon;
            const lit = index <= active || (!loading && active === -1 && index === 0);
            return (
              <motion.div
                key={node.label}
                initial={{ opacity: 0, x: 12 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: index * 0.05 }}
                className={`relative flex items-center gap-3 rounded-md border p-3 ${
                  lit ? 'border-cyan/50 bg-cyan/10' : 'border-slate-800 bg-slate-950/40'
                }`}
              >
                <div className={`grid h-11 w-11 place-items-center rounded-md border ${lit ? 'border-cyan/60 text-cyan' : 'border-slate-700 text-slate-500'}`}>
                  <Icon className="h-5 w-5" />
                </div>
                <div>
                  <div className="font-mono text-sm text-white">{node.label}</div>
                  <div className="text-xs text-slate-500">{lit ? 'active signal locked' : 'waiting'}</div>
                </div>
              </motion.div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
