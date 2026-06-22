import React from 'react'
import { motion } from 'framer-motion'
import { useStore } from '../../stores/useStore'

const STATUS_STYLE = {
  done: 'border-normal/35 bg-normal/10 text-normal',
  active: 'border-accent-blue/45 bg-accent-blue/10 text-accent-blue',
  wait: 'border-border-dim bg-bg/40 text-text-muted',
  warn: 'border-warning/40 bg-warning/10 text-warning',
}

function Step({ index, title, detail, status }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.04 }}
      className={`min-h-[76px] rounded-lg border px-3 py-2 ${STATUS_STYLE[status] || STATUS_STYLE.wait}`}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="font-display text-sm font-bold tracking-wider">{String(index + 1).padStart(2, '0')}</span>
        <span className="font-mono text-[9px] uppercase">
          {status === 'done' ? 'DONE' : status === 'active' ? 'ACTIVE' : status === 'warn' ? 'CHECK' : 'WAIT'}
        </span>
      </div>
      <p className="font-mono text-xs text-text-primary mt-2 truncate">{title}</p>
      <p className="font-mono text-[10px] text-text-muted mt-1 truncate">{detail}</p>
    </motion.div>
  )
}

export default function DemoProgress() {
  const {
    realtimeConnected,
    chambers,
    selectedChamber,
    selectedLot,
    lots,
    analysisResult,
    isAnalyzing,
    maintenanceAction,
  } = useStore()

  const selected = selectedChamber ? chambers[selectedChamber] : null
  const activeAction = maintenanceAction || selected?.realtime?.active_action
  const hasStream = realtimeConnected && Object.keys(chambers || {}).length > 0
  const hasWaferMap = (lots || []).length > 0
  const hasAnalysis = Boolean(analysisResult)
  const needsAction = hasAnalysis && analysisResult.case !== 'CASE_0'
  const recoveryMode = activeAction || selected?.realtime?.scenario === 'post_pm_recovery'

  const steps = [
    {
      title: 'Realtime stream',
      detail: hasStream ? `${Object.keys(chambers).length} chambers receiving` : 'waiting for simulator',
      status: hasStream ? 'done' : 'active',
    },
    {
      title: 'Chamber focus',
      detail: selectedChamber || 'select a chamber',
      status: selectedChamber ? 'done' : hasStream ? 'active' : 'wait',
    },
    {
      title: 'Wafer map linked',
      detail: selectedLot ? selectedLot.wafer_id : hasWaferMap ? `${lots.length} maps ready` : 'waiting for inspection',
      status: selectedLot ? 'done' : hasWaferMap ? 'active' : selectedChamber ? 'active' : 'wait',
    },
    {
      title: 'AI reasoning',
      detail: hasAnalysis ? `${analysisResult.case} / ${analysisResult.vision_result?.defect_type || 'none'}` : isAnalyzing ? 'running FDC + Vision' : 'analysis not started',
      status: hasAnalysis ? 'done' : isAnalyzing ? 'active' : selectedLot ? 'active' : 'wait',
    },
    {
      title: 'Operator action',
      detail: activeAction ? activeAction.action_type : needsAction ? 'action recommended' : 'no action yet',
      status: activeAction ? 'done' : needsAction ? 'active' : hasAnalysis ? 'done' : 'wait',
    },
    {
      title: 'Recovery watch',
      detail: recoveryMode ? 'post PM recovery stream' : 'waiting for action',
      status: recoveryMode ? 'active' : activeAction ? 'active' : 'wait',
    },
  ]

  return (
    <motion.div
      initial={{ opacity: 0, y: -8 }}
      animate={{ opacity: 1, y: 0 }}
      className="panel-glass rounded-lg p-4 border border-accent-blue/15 corner-bracket"
    >
      <div className="flex items-center justify-between gap-4 mb-3">
        <div>
          <p className="section-header">LIVE DEMO FLOW</p>
          <p className="font-mono text-[10px] text-text-muted">
            {selectedChamber ? `${selectedChamber} / ${selected?.realtime?.step_name || 'READY'}` : 'select chamber to follow the scenario'}
          </p>
        </div>
        <div className={`font-mono text-[10px] px-2 py-1 rounded border ${
          recoveryMode ? STATUS_STYLE.active : hasStream ? STATUS_STYLE.done : STATUS_STYLE.warn
        }`}>
          {recoveryMode ? 'RECOVERY MONITORING' : hasStream ? 'STREAM ONLINE' : 'STREAM WAITING'}
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-2">
        {steps.map((step, index) => (
          <Step key={step.title} index={index} {...step} />
        ))}
      </div>
    </motion.div>
  )
}
