import { Wrench, Zap } from 'lucide-react';
import { pct } from '../utils/format';

export default function RecommendationCard({ analysis, selected }) {
  const defect = analysis?.vision_result?.defect_type || selected?.top_defect || 'none';
  const confidence = analysis?.vision_result?.confidence ?? (selected?.status === 'anomaly' ? 0.84 : 0.62);
  const risk = analysis?.case === 'CASE_1' ? 'HIGH' : analysis?.case === 'CASE_2' ? 'MEDIUM' : 'LOW';
  const action =
    analysis?.case === 'CASE_1'
      ? 'RF matching 점검 및 챔버 클리닝'
      : analysis?.case === 'CASE_2'
        ? '파티클 소스 추적 및 웨이퍼 핸들링 점검'
        : '정상 모니터링 유지';

  return (
    <div className="panel rounded-lg p-4">
      <div className="mb-3 flex items-center justify-between">
        <div>
          <h3 className="font-semibold text-white">Maintenance Recommendation</h3>
          <p className="text-xs text-slate-500">AI generated action brief</p>
        </div>
        <Wrench className="h-5 w-5 text-cyan" />
      </div>
      <div className="space-y-3 text-sm">
        <Row label="Likely Root Cause" value={defect === 'Edge-Ring' ? 'Plasma edge non-uniformity' : `${defect} pattern source`} />
        <Row label="Confidence" value={pct(confidence, 1)} />
        <Row label="Suggested Maintenance" value={action} />
        <Row label="Risk Level" value={risk} accent={risk === 'HIGH' ? '#EF4444' : risk === 'MEDIUM' ? '#F59E0B' : '#10B981'} />
        <div className="rounded-md border border-cyan/20 bg-cyan/5 p-3">
          <div className="mb-1 flex items-center gap-2 text-xs uppercase text-cyan">
            <Zap className="h-4 w-4" />
            Expected Effect
          </div>
          <p className="text-xs leading-5 text-slate-300">Defect excursion containment, PM timing optimization, and reduced false-alarm review load.</p>
        </div>
      </div>
    </div>
  );
}

function Row({ label, value, accent }) {
  return (
    <div className="flex items-start justify-between gap-3 border-b border-slate-800 pb-2">
      <span className="text-xs text-slate-500">{label}</span>
      <span className="max-w-[230px] text-right font-mono text-xs text-slate-100" style={{ color: accent }}>
        {value}
      </span>
    </div>
  );
}
