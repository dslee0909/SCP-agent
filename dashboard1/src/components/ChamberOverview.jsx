import { AlertTriangle, CheckCircle2, Gauge, Layers3 } from 'lucide-react';
import { motion } from 'framer-motion';
import { useDashboardStore } from '../stores/dashboardStore';
import { pct } from '../utils/format';
import CaseDetectionPanel from './CaseDetectionPanel.jsx';
import RecommendationCard from './RecommendationCard.jsx';

export default function ChamberOverview() {
  const chambers = useDashboardStore((state) => state.chambers);
  const selectedChamberId = useDashboardStore((state) => state.selectedChamberId);
  const analysis = useDashboardStore((state) => state.analysis);
  const items = Object.values(chambers);
  const selected = chambers[selectedChamberId] || {};
  const counts = {
    total: items.length,
    anomaly: items.filter((item) => item.status === 'anomaly').length,
    warning: items.filter((item) => item.status === 'warning').length,
    normal: items.filter((item) => item.status === 'normal').length,
  };

  return (
    <section className="grid grid-cols-1 gap-4 2xl:grid-cols-[1fr_420px]">
      <div className="panel rounded-lg p-4">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h2 className="text-lg font-semibold text-white">Chamber Health Overview</h2>
            <p className="text-xs text-slate-500">{selected.summary || 'Waiting for chamber telemetry'}</p>
          </div>
          <Gauge className="h-5 w-5 text-cyan" />
        </div>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Kpi icon={<Layers3 />} label="Total Chambers" value={counts.total} color="#00D4FF" />
          <Kpi icon={<AlertTriangle />} label="Anomaly" value={counts.anomaly} color="#EF4444" />
          <Kpi icon={<AlertTriangle />} label="Warning" value={counts.warning} color="#F59E0B" />
          <Kpi icon={<CheckCircle2 />} label="Normal" value={counts.normal} color="#10B981" />
        </div>
        <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-4">
          <Detail label="Selected" value={selected.chamber_id || '-'} />
          <Detail label="Defect Rate" value={pct(selected.defect_rate)} />
          <Detail label="Top Defect" value={selected.top_defect || '-'} />
          <Detail label="Lots Since PM" value={selected.lots_since_pm ?? '-'} />
        </div>
      </div>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 2xl:grid-cols-1">
        <CaseDetectionPanel caseName={analysis?.case} />
        <RecommendationCard analysis={analysis} selected={selected} />
      </div>
    </section>
  );
}

function Kpi({ icon, label, value, color }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      className="rounded-md border border-slate-700/70 bg-slate-950/50 p-4"
    >
      <div className="flex items-center justify-between">
        <span className="text-slate-400 [&>svg]:h-5 [&>svg]:w-5" style={{ color }}>
          {icon}
        </span>
        <span className="font-mono text-2xl font-semibold text-white">{value}</span>
      </div>
      <div className="mt-3 text-xs uppercase tracking-wide text-slate-500">{label}</div>
      <div className="mt-2 h-1 rounded-full bg-slate-800">
        <motion.div initial={{ width: 0 }} animate={{ width: `${Math.min(100, value * 16 + 16)}%` }} className="h-full rounded-full" style={{ backgroundColor: color }} />
      </div>
    </motion.div>
  );
}

function Detail({ label, value }) {
  return (
    <div className="rounded-md border border-slate-800 bg-slate-950/40 px-3 py-2">
      <div className="text-[10px] uppercase text-slate-500">{label}</div>
      <div className="truncate font-mono text-sm text-slate-100">{value}</div>
    </div>
  );
}
