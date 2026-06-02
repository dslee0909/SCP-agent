import { Suspense, lazy } from 'react';
import { Eye } from 'lucide-react';
import { useDashboardStore } from '../stores/dashboardStore';

const WaferVisualizer = lazy(() => import('../three/WaferVisualizer.jsx'));

export default function WaferPanel() {
  const analysis = useDashboardStore((state) => state.analysis);
  const chamberId = useDashboardStore((state) => state.selectedChamberId);
  const waferId = useDashboardStore((state) => state.selectedWaferId);

  return (
    <section className="panel rounded-lg p-4">
      <div className="mb-3 flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold text-white">3D Wafer Visualizer</h2>
          <p className="text-xs text-slate-500">{waferId || 'No wafer selected'} | raw wafer and Grad-CAM hologram</p>
        </div>
        <Eye className="h-5 w-5 text-cyan" />
      </div>
      <div className="h-[430px] overflow-hidden rounded-lg border border-slate-800 bg-slate-950/50">
        <Suspense fallback={<div className="grid h-full place-items-center text-cyan">Loading wafer renderer...</div>}>
          <WaferVisualizer chamberId={chamberId} waferId={waferId} gradcam={analysis?.vision_result?.gradcam} />
        </Suspense>
      </div>
    </section>
  );
}
