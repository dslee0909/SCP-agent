import { Activity, Cpu, RadioTower, ShieldCheck } from 'lucide-react';
import { motion } from 'framer-motion';

export default function Header() {
  return (
    <header className="mx-auto mb-4 flex max-w-[1800px] flex-col gap-3 rounded-lg border border-cyan/20 bg-panel/60 px-5 py-4 shadow-glow md:flex-row md:items-center md:justify-between">
      <div>
        <div className="flex items-center gap-3">
          <motion.div
            animate={{ boxShadow: ['0 0 10px #00D4FF44', '0 0 28px #00D4FF99', '0 0 10px #00D4FF44'] }}
            transition={{ duration: 2.2, repeat: Infinity }}
            className="grid h-11 w-11 place-items-center rounded-md border border-cyan/40 bg-cyan/10"
          >
            <Cpu className="h-6 w-6 text-cyan" />
          </motion.div>
          <div>
            <h1 className="text-2xl font-semibold tracking-normal text-white md:text-3xl">SCP Agent</h1>
            <p className="text-sm text-slate-400">Semiconductor Copilot Agent | FDC + Vision + LLM Multi-Agent Control Center</p>
          </div>
        </div>
      </div>
      <div className="grid grid-cols-3 gap-2 text-xs text-slate-300 md:w-[520px]">
        <StatusPill icon={<Activity />} label="FDC Monitor" value="ONLINE" />
        <StatusPill icon={<RadioTower />} label="Qwen 2.5" value="LOCAL" />
        <StatusPill icon={<ShieldCheck />} label="FAB Risk" value="LIVE" />
      </div>
    </header>
  );
}

function StatusPill({ icon, label, value }) {
  return (
    <div className="flex items-center gap-2 rounded-md border border-slate-700/80 bg-slate-950/60 px-3 py-2">
      <span className="text-cyan [&>svg]:h-4 [&>svg]:w-4">{icon}</span>
      <span className="min-w-0">
        <span className="block truncate text-[10px] uppercase text-slate-500">{label}</span>
        <span className="block truncate font-mono text-cyan">{value}</span>
      </span>
    </div>
  );
}
