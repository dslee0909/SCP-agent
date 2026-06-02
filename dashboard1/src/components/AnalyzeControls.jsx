import { motion } from 'framer-motion';
import { Play, ScanSearch } from 'lucide-react';
import { useDashboardStore } from '../stores/dashboardStore';

export default function AnalyzeControls() {
  const lots = useDashboardStore((state) => state.lots);
  const selectedChamberId = useDashboardStore((state) => state.selectedChamberId);
  const selectedLotId = useDashboardStore((state) => state.selectedLotId);
  const selectedWaferId = useDashboardStore((state) => state.selectedWaferId);
  const selectLot = useDashboardStore((state) => state.selectLot);
  const setWafer = useDashboardStore((state) => state.setWafer);
  const runAnalysis = useDashboardStore((state) => state.runAnalysis);
  const loading = useDashboardStore((state) => state.loading.analysis);

  const wafers = lots.map((lot) => lot.wafer_id || lot.wafer || lot.map_file).filter(Boolean);

  return (
    <section className="panel rounded-lg p-4">
      <div className="grid grid-cols-1 gap-3 md:grid-cols-[1fr_1fr_1fr_auto] md:items-end">
        <Select label="Chamber" value={selectedChamberId} disabled>
          <option>{selectedChamberId}</option>
        </Select>
        <Select label="Lot" value={selectedLotId} onChange={(event) => selectLot(event.target.value)}>
          {lots.map((lot) => {
            const id = lot.lot_id || lot.lot;
            return (
              <option key={id} value={id}>
                {id}
              </option>
            );
          })}
        </Select>
        <Select label="Wafer" value={selectedWaferId} onChange={(event) => setWafer(event.target.value)}>
          {wafers.map((wafer) => (
            <option key={wafer} value={wafer}>
              {wafer}
            </option>
          ))}
        </Select>
        <motion.button
          whileTap={{ scale: 0.96 }}
          onClick={runAnalysis}
          disabled={loading || !selectedChamberId}
          className="flex h-11 items-center justify-center gap-2 rounded-md border border-cyan/60 bg-cyan/15 px-5 font-mono text-sm font-semibold text-cyan shadow-glow transition hover:bg-cyan/25 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {loading ? <ScanSearch className="h-4 w-4 animate-pulse" /> : <Play className="h-4 w-4" />}
          ANALYZE
        </motion.button>
      </div>
    </section>
  );
}

function Select({ label, children, ...props }) {
  return (
    <label className="block">
      <span className="mb-1 block text-[10px] uppercase tracking-wide text-slate-500">{label}</span>
      <select
        {...props}
        className="h-11 w-full rounded-md border border-slate-700 bg-slate-950/70 px-3 font-mono text-sm text-slate-100 outline-none transition focus:border-cyan/70"
      >
        {children}
      </select>
    </label>
  );
}
