import React from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { useStore } from '../../stores/useStore'

const SENSOR_COLORS = {
  critical: { bg: 'bg-critical/15', border: 'border-critical/50', text: 'text-critical', dot: '#EF4444' },
  warning: { bg: 'bg-warning/15', border: 'border-warning/50', text: 'text-warning', dot: '#F59E0B' },
}

const CASE_COLORS = {
  CASE_0: '#10B981',
  CASE_1: '#EF4444',
  CASE_2: '#F59E0B',
  CASE_3: '#00D4FF',
}

function SensorNode({ sensor, index }) {
  const style = SENSOR_COLORS[sensor.level] || SENSOR_COLORS.warning
  return (
    <motion.div
      initial={{ opacity: 0, x: -20 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ delay: 0.1 + index * 0.08 }}
      className={`flex items-center gap-2 px-3 py-2 rounded border ${style.bg} ${style.border}`}
    >
      <div className="w-2 h-2 rounded-full flex-shrink-0" style={{ background: style.dot }} />
      <div className="flex-1 min-w-0">
        <p className={`font-mono text-[11px] font-semibold ${style.text} truncate`}>{sensor.sensor}</p>
        <p className="font-mono text-[9px] text-text-muted">Z={sensor.zscore}</p>
      </div>
    </motion.div>
  )
}

function CauseNode({ cause, index }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: 0.3 + index * 0.1 }}
      className="flex items-center gap-2 px-3 py-2 rounded border border-accent-blue/20 bg-accent-blue/5"
    >
      <div className="flex-1 min-w-0">
        <p className="font-mono text-[11px] text-text-primary truncate">{cause.cause}</p>
        <p className="font-mono text-[9px] text-text-muted">{cause.process} · {(cause.confidence * 100).toFixed(0)}%</p>
      </div>
      <div className="flex-shrink-0">
        <div className="w-10 h-1.5 rounded bg-bg/60 overflow-hidden">
          <motion.div
            className="h-full rounded bg-accent-blue"
            initial={{ width: 0 }}
            animate={{ width: `${cause.confidence * 100}%` }}
            transition={{ delay: 0.5 + index * 0.1, duration: 0.4 }}
          />
        </div>
      </div>
    </motion.div>
  )
}

function ActionNode({ action, index }) {
  return (
    <motion.div
      initial={{ opacity: 0, x: 20 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ delay: 0.5 + index * 0.1 }}
      className="flex items-center gap-2 px-3 py-2 rounded border border-normal/20 bg-normal/5"
    >
      <span className="font-mono text-[10px] text-normal font-bold flex-shrink-0">P{action.priority}</span>
      <div className="flex-1 min-w-0">
        <p className="font-mono text-[11px] text-text-primary truncate">{action.action}</p>
        <p className="font-mono text-[9px] text-text-muted">{action.hours}h · 성공률 {(action.success_rate * 100).toFixed(0)}%</p>
      </div>
    </motion.div>
  )
}

function FlowArrow({ color = '#334155', delay = 0 }) {
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ delay }}
      className="flex items-center justify-center py-1"
    >
      <svg width="24" height="16" viewBox="0 0 24 16">
        <motion.path
          d="M12 0 L12 10 M6 6 L12 12 L18 6"
          stroke={color}
          strokeWidth="1.5"
          fill="none"
          strokeLinecap="round"
          initial={{ pathLength: 0 }}
          animate={{ pathLength: 1 }}
          transition={{ delay: delay + 0.1, duration: 0.3 }}
        />
      </svg>
    </motion.div>
  )
}

export default function CausalFlowPanel() {
  const { analysisResult } = useStore()

  if (!analysisResult?.maintenance) return null

  const { maintenance } = analysisResult
  const caseKey = analysisResult.case || 'CASE_0'
  const caseColor = CASE_COLORS[caseKey] || CASE_COLORS.CASE_0
  const sensors = maintenance.causal_links || []
  const causes = maintenance.all_root_causes || []
  const actions = maintenance.all_solutions || []
  const inspections = maintenance.inspection_items || []
  const policy = maintenance.fab_action_policy || {}

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4 }}
      className="panel-glass rounded-lg p-4 border border-accent-blue/15 corner-bracket"
    >
      <div className="flex items-center justify-between mb-4">
        <div>
          <p className="section-header mb-0">ROOT CAUSE ANALYSIS</p>
          <p className="font-mono text-[10px] text-text-muted mt-0.5">센서 이상 → 추정 원인 → 권고 조치 인과 흐름</p>
        </div>
        {policy.engineer_call_level && (
          <span className="font-mono text-[10px] px-2 py-0.5 rounded border border-accent-blue/30 bg-accent-blue/10 text-accent-blue">
            엔지니어 {policy.engineer_call_level}
          </span>
        )}
      </div>

      <div className="grid grid-cols-3 gap-4">
        {/* Column 1: Sensor Anomalies */}
        <div>
          <p className="font-mono text-[9px] text-text-muted tracking-widest mb-2">SENSOR ANOMALIES</p>
          {sensors.length > 0 ? (
            <div className="space-y-1.5">
              {sensors.map((s, i) => <SensorNode key={i} sensor={s} index={i} />)}
            </div>
          ) : (
            <div className="px-3 py-2 rounded border border-border-dim bg-bg/30">
              <p className="font-mono text-[10px] text-text-muted">센서 이상 없음</p>
              <p className="font-mono text-[9px] text-text-muted">비-FDC 원인 의심</p>
            </div>
          )}
        </div>

        {/* Column 2: Root Causes */}
        <div>
          <p className="font-mono text-[9px] text-text-muted tracking-widest mb-2">ROOT CAUSES</p>
          {causes.length > 0 ? (
            <div className="space-y-1.5">
              {causes.map((c, i) => <CauseNode key={i} cause={c} index={i} />)}
            </div>
          ) : (
            <div className="px-3 py-2 rounded border border-border-dim bg-bg/30">
              <p className="font-mono text-[10px] text-text-primary">{maintenance.root_cause}</p>
              <p className="font-mono text-[9px] text-text-muted">{maintenance.root_cause_description}</p>
            </div>
          )}
        </div>

        {/* Column 3: Recommended Actions */}
        <div>
          <p className="font-mono text-[9px] text-text-muted tracking-widest mb-2">RECOMMENDED ACTIONS</p>
          {actions.length > 0 ? (
            <div className="space-y-1.5">
              {actions.map((a, i) => <ActionNode key={i} action={a} index={i} />)}
            </div>
          ) : (
            <div className="px-3 py-2 rounded border border-normal/20 bg-normal/5">
              <p className="font-mono text-[11px] text-text-primary">{maintenance.action}</p>
              <p className="font-mono text-[9px] text-text-muted">{maintenance.repair_hours}h · 성공률 {((maintenance.success_rate || 0) * 100).toFixed(0)}%</p>
            </div>
          )}
        </div>
      </div>

      {/* Flow arrows between columns (SVG overlay) */}
      <svg className="absolute inset-0 pointer-events-none" style={{ width: '100%', height: '100%' }}>
        <defs>
          <marker id="arrowhead" markerWidth="6" markerHeight="4" refX="5" refY="2" orient="auto">
            <polygon points="0 0, 6 2, 0 4" fill={caseColor + '60'} />
          </marker>
        </defs>
      </svg>

      {/* Inspection Items */}
      {inspections.length > 0 && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.6 }}
          className="mt-4 pt-3 border-t border-border-dim"
        >
          <p className="font-mono text-[9px] text-text-muted tracking-widest mb-2">INSPECTION CHECKLIST</p>
          <div className="grid grid-cols-2 gap-1.5">
            {inspections.map((item, i) => (
              <motion.div
                key={i}
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: 0.7 + i * 0.05 }}
                className="flex items-center gap-2 px-2 py-1.5 rounded bg-bg/30"
              >
                <div className="w-3.5 h-3.5 rounded border border-accent-blue/30 flex items-center justify-center flex-shrink-0">
                  <span className="font-mono text-[8px] text-accent-blue">{i + 1}</span>
                </div>
                <p className="font-mono text-[10px] text-text-primary">{item}</p>
              </motion.div>
            ))}
          </div>
        </motion.div>
      )}

      {/* Auto-stop warning */}
      {policy.auto_stop && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.8 }}
          className="mt-3 px-3 py-2 rounded border border-critical/40 bg-critical/10 flex items-center gap-2"
        >
          <span className="font-mono text-xs text-critical font-bold">⚠</span>
          <p className="font-mono text-[10px] text-critical">자동 라인 중단 정책 적용 — 즉시 {policy.engineer_call_level} 엔지니어 호출 필요</p>
        </motion.div>
      )}
    </motion.div>
  )
}
