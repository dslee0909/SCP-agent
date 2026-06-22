import React from 'react'
import { motion } from 'framer-motion'
import { useStore } from '../../stores/useStore'

export default function LotSelector() {
  const {
    lots,
    selectedChamber,
    selectedLot,
    selectLot,
    analyze,
    isAnalyzing,
    analysisStep,
    resetAnalysis,
  } = useStore()

  const steps = [
    '센서 시계열 분석 중...',
    '웨이퍼맵 CNN 분석 중...',
    'FDC + Vision 결과 결합 중...',
    '조치 권고 생성 중...',
  ]

  return (
    <div className="panel-glass rounded-lg p-4 relative corner-bracket">
      <div className="flex items-center justify-between mb-3">
        <div>
          <p className="section-header mb-0">
            MATCHED WAFER MAPS — {selectedChamber}
          </p>
          <p className="font-mono text-[10px] text-text-muted mt-1">
            센서 데이터와 같은 시간축으로 생성된 웨이퍼맵을 선택해 AI 분석을 실행합니다.
          </p>
        </div>
        {selectedLot && !isAnalyzing && (
          <button
            onClick={resetAnalysis}
            className="font-mono text-[10px] text-text-muted border border-border-dim px-2 py-0.5 rounded hover:border-accent-blue/30 hover:text-accent-blue transition-colors"
          >
            초기화
          </button>
        )}
      </div>

      <div className="flex gap-3 overflow-x-auto pb-2 mb-3">
        {lots.length === 0 ? (
          <div className="min-h-[92px] flex items-center">
            <p className="font-mono text-sm text-text-muted">
              아직 이 챔버에 매칭된 웨이퍼맵이 없습니다. wafermap simulator 수신을 기다리는 중입니다.
            </p>
          </div>
        ) : (
          lots.map((lot, i) => {
            const isDefect = lot.is_defect || lot.failure_type !== 'none'
            return (
              <motion.button
                key={lot.wafer_id || `${lot.lot_id}-${i}`}
                initial={{ opacity: 0, scale: 0.94 }}
                animate={{ opacity: 1, scale: 1 }}
                transition={{ delay: i * 0.03 }}
                onClick={() => selectLot(lot)}
                className={`flex-shrink-0 text-left p-3 rounded border transition-all duration-200 min-w-[170px] ${
                  selectedLot?.wafer_id === lot.wafer_id
                    ? 'bg-accent-blue/10 border-accent-blue/50 shadow-neon-blue'
                    : isDefect
                    ? 'bg-critical/5 border-critical/30 hover:border-critical/60'
                    : 'bg-bg/30 border-border-dim hover:border-accent-blue/20'
                }`}
              >
                <p className="font-display text-xs font-bold text-text-primary mb-1 truncate">{lot.lot_id || lot.wafer_id}</p>
                <p className="font-mono text-[9px] text-text-muted mb-1.5 truncate">{lot.timestamp}</p>
                <div className="flex items-center justify-between gap-2">
                  <span className={`text-[10px] font-mono font-semibold ${isDefect ? 'text-critical' : 'text-normal'}`}>
                    불량 {(Number(lot.defect_rate || 0) * 100).toFixed(1)}%
                  </span>
                  <span className="font-mono text-[9px] text-text-muted truncate">{lot.failure_type || 'none'}</span>
                </div>
                <p className="font-mono text-[9px] text-text-muted mt-1 truncate">
                  {lot.scenario_type || lot.run_id || 'realtime'}
                </p>
              </motion.button>
            )
          })
        )}
      </div>

      {selectedLot && (
        <div className="flex items-center gap-4">
          {!isAnalyzing ? (
            <motion.button
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              onClick={analyze}
              className="px-6 py-2 bg-accent-blue/10 border border-accent-blue/50 rounded font-display text-xs text-accent-blue tracking-widest hover:bg-accent-blue/20 hover:shadow-neon-blue transition-all duration-200 uppercase"
            >
              {selectedLot.lot_id || selectedLot.wafer_id} 분석 시작
            </motion.button>
          ) : (
            <div className="flex items-center gap-4">
              <div className="flex items-center gap-2">
                <div className="w-2 h-2 bg-accent-blue rounded-full animate-ping" />
                <span className="font-mono text-xs text-accent-blue">
                  {steps[analysisStep - 1] || '분석 준비 중...'}
                </span>
              </div>
              <div className="flex gap-1">
                {steps.map((_, i) => (
                  <div
                    key={i}
                    className={`h-1 w-6 rounded-full transition-all duration-500 ${
                      i < analysisStep ? 'bg-accent-blue' :
                      i === analysisStep - 1 ? 'bg-accent-blue/60 animate-pulse' : 'bg-border-dim'
                    }`}
                  />
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
