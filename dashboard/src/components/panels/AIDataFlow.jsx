import React from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { useStore } from '../../stores/useStore'

const NODES = [
  { id: 'sensor', label: 'Sensor Data', sub: 'FDC 원시 데이터', icon: '◈', color: '#00D4FF' },
  { id: 'fdc', label: 'FDC Agent', sub: 'Z-score + 드리프트 분석', icon: '⬡', color: '#7C3AED' },
  { id: 'vision', label: 'Vision Agent', sub: 'ResNet18 CNN 분류', icon: '◎', color: '#00D4FF' },
  { id: 'orch', label: 'Orchestrator', sub: 'CASE 0/1/2/3 판정', icon: '⊕', color: '#7C3AED' },
  { id: 'llm', label: 'Qwen 2.5 7B', sub: 'LLM 자연어 추론', icon: '◉', color: '#F59E0B' },
  { id: 'rec', label: '정비 권고', sub: '조치 계획 생성', icon: '✦', color: '#10B981' },
]

function AgentNode({ node, isActive, isComplete }) {
  return (
    <motion.div
      className="relative flex items-center gap-3 p-3 rounded border transition-all duration-500"
      style={{
        borderColor: isActive ? node.color + '80' : isComplete ? node.color + '40' : '#1E293B',
        background: isActive ? node.color + '15' : isComplete ? node.color + '08' : 'rgba(15,23,42,0.4)',
        boxShadow: isActive ? `0 0 20px ${node.color}30` : 'none',
      }}
      animate={isActive ? { scale: [1, 1.02, 1] } : { scale: 1 }}
      transition={{ duration: 0.5, repeat: isActive ? Infinity : 0 }}
    >
      {isActive && (
        <motion.div
          className="absolute top-0 left-0 h-0.5 rounded-t"
          style={{ background: node.color }}
          initial={{ width: '0%' }}
          animate={{ width: '100%' }}
          transition={{ duration: 0.8 }}
        />
      )}

      <div
        className="w-8 h-8 rounded flex items-center justify-center text-base flex-shrink-0"
        style={{
          background: `${node.color}20`,
          border: `1px solid ${node.color}40`,
          color: node.color,
          textShadow: isActive ? `0 0 8px ${node.color}` : 'none'
        }}
      >
        {node.icon}
      </div>

      <div className="flex-1 min-w-0">
        <p className="font-mono text-xs font-semibold text-text-primary leading-tight">{node.label}</p>
        <p className="font-mono text-[9px] text-text-muted">{node.sub}</p>
      </div>

      {isComplete && (
        <motion.div initial={{ scale: 0 }} animate={{ scale: 1 }} className="text-normal text-sm flex-shrink-0">
          ✓
        </motion.div>
      )}

      {isActive && (
        <div className="flex gap-0.5 flex-shrink-0">
          {[0, 1, 2].map(i => (
            <motion.div
              key={i}
              className="w-1 h-1 rounded-full"
              style={{ background: node.color }}
              animate={{ opacity: [0.3, 1, 0.3], scale: [0.8, 1.2, 0.8] }}
              transition={{ duration: 0.6, delay: i * 0.2, repeat: Infinity }}
            />
          ))}
        </div>
      )}
    </motion.div>
  )
}

export default function AIDataFlow() {
  const { isAnalyzing, analysisStep, analysisResult } = useStore()

  const getNodeState = (index) => {
    if (!isAnalyzing && !analysisResult) return { isActive: false, isComplete: false }
    if (analysisResult && !isAnalyzing) return { isActive: false, isComplete: true }
    const stepMap = { 0: -1, 1: 0, 2: [1, 2], 3: [3, 4], 4: 5 }
    const active = stepMap[analysisStep]
    if (Array.isArray(active)) {
      return { isActive: active.includes(index), isComplete: index < active[0] }
    }
    return { isActive: index === active, isComplete: active !== undefined && index < active }
  }

  const CASE_KO = {
    CASE_0: '정상',
    CASE_1: '센서 이상 + 웨이퍼 불량',
    CASE_2: '웨이퍼 불량 (센서 정상)',
    CASE_3: '오경보 가능성',
  }

  return (
    <div className="panel-glass rounded-lg p-4 relative corner-bracket">
      <div className="flex items-center justify-between mb-3">
        <p className="section-header mb-0">AI 에이전트 파이프라인</p>
        {isAnalyzing && (
          <motion.div
            animate={{ opacity: [1, 0.5, 1] }}
            transition={{ duration: 1, repeat: Infinity }}
            className="flex items-center gap-1.5"
          >
            <div className="w-1.5 h-1.5 rounded-full bg-accent-blue" />
            <span className="font-mono text-[10px] text-accent-blue">처리 중</span>
          </motion.div>
        )}
        {analysisResult && !isAnalyzing && (
          <span className="font-mono text-[10px] text-normal">완료</span>
        )}
      </div>

      <div className="grid grid-cols-2 gap-2">
        {NODES.map((node, i) => {
          const { isActive, isComplete } = getNodeState(i)
          return <AgentNode key={node.id} node={node} isActive={isActive} isComplete={isComplete} index={i} />
        })}
      </div>

      <AnimatePresence>
        {analysisResult?.case && (
          <motion.div
            initial={{ opacity: 0, y: 10, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0 }}
            className="mt-3 pt-3 border-t border-border-dim"
          >
            <div className={`p-3 rounded border text-center ${
              analysisResult.case === 'CASE_0' ? 'bg-normal/10 border-normal/40' :
              analysisResult.case === 'CASE_1' ? 'bg-critical/10 border-critical/40' :
              analysisResult.case === 'CASE_2' ? 'bg-warning/10 border-warning/40' :
              'bg-accent-blue/10 border-accent-blue/40'
            }`}>
              <motion.p
                initial={{ scale: 0.5 }}
                animate={{ scale: 1 }}
                transition={{ type: 'spring', stiffness: 300 }}
                className={`font-display text-xl font-black tracking-widest ${
                  analysisResult.case === 'CASE_0' ? 'text-normal' :
                  analysisResult.case === 'CASE_1' ? 'text-critical' :
                  analysisResult.case === 'CASE_2' ? 'text-warning' : 'text-accent-blue'
                }`}
              >
                {analysisResult.case}
              </motion.p>
              <p className="font-mono text-[10px] text-text-muted mt-1">
                {CASE_KO[analysisResult.case] || ''}
              </p>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
