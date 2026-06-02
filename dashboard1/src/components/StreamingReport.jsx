import { TerminalSquare } from 'lucide-react';
import { useDashboardStore } from '../stores/dashboardStore';

export default function StreamingReport() {
  const report = useDashboardStore((state) => state.reportText);
  const analysis = useDashboardStore((state) => state.analysis);
  const loading = useDashboardStore((state) => state.loading.analysis);

  return (
    <section className="panel rounded-lg p-4">
      <div className="mb-3 flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold text-white">Streaming AI Report</h2>
          <p className="text-xs text-slate-500">Situation Summary | Root Cause | Impact Analysis | Recommended Action | Urgency</p>
        </div>
        <TerminalSquare className="h-5 w-5 text-cyan" />
      </div>
      <div className="scanline min-h-[260px] rounded-lg border border-cyan/20 bg-black p-4 font-mono text-sm leading-7 text-cyan/90 shadow-inner">
        <div className="mb-2 text-xs text-slate-500">scp-agent://local-llm/qwen2.5:7b</div>
        <pre className={`whitespace-pre-wrap ${loading || report ? 'terminal-caret' : ''}`}>
          {report || analysis?.llm_report || 'Awaiting analysis command...'}
        </pre>
      </div>
    </section>
  );
}
