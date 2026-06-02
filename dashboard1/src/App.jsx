import { Suspense, lazy, useEffect } from 'react';
import { motion } from 'framer-motion';
import Header from './components/Header.jsx';
import ChamberList from './components/ChamberList.jsx';
import ChamberOverview from './components/ChamberOverview.jsx';
import SensorAnalytics from './components/SensorAnalytics.jsx';
import WaferPanel from './components/WaferPanel.jsx';
import AIDataFlow from './components/AIDataFlow.jsx';
import StreamingReport from './components/StreamingReport.jsx';
import AnalyzeControls from './components/AnalyzeControls.jsx';
import { useDashboardStore } from './stores/dashboardStore';

const FabCommandCenter = lazy(() => import('./three/FabCommandCenter.jsx'));

export default function App() {
  const loadChambers = useDashboardStore((state) => state.loadChambers);

  useEffect(() => {
    loadChambers();
  }, [loadChambers]);

  return (
    <main className="min-h-screen bg-void px-4 py-4 font-display text-text md:px-6">
      <Header />
      <div className="mx-auto grid max-w-[1800px] grid-cols-1 gap-4">
        <motion.section
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.7 }}
          className="panel h-[42vh] min-h-[360px] overflow-hidden rounded-lg"
        >
          <Suspense fallback={<div className="flex h-full items-center justify-center text-cyan">Loading FAB scene...</div>}>
            <FabCommandCenter />
          </Suspense>
        </motion.section>

        <section className="grid grid-cols-1 gap-4 xl:grid-cols-[360px_1fr]">
          <ChamberList />
          <div className="grid grid-cols-1 gap-4">
            <AnalyzeControls />
            <ChamberOverview />
          </div>
        </section>

        <SensorAnalytics />

        <section className="grid grid-cols-1 gap-4 xl:grid-cols-[1fr_520px]">
          <WaferPanel />
          <AIDataFlow />
        </section>

        <StreamingReport />
      </div>
    </main>
  );
}
