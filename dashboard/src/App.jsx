import React, { useEffect } from 'react'
import { useStore } from './stores/useStore'
import Header from './components/layout/Header'
import FabScene from './components/three/FabScene'
import ChamberList from './components/panels/ChamberList'
import ChamberOverview from './components/panels/ChamberOverview'
import SensorAnalytics from './components/panels/SensorAnalytics'
import WaferViewer from './components/panels/WaferViewer'
import AIDataFlow from './components/panels/AIDataFlow'
import StreamingReport from './components/panels/StreamingReport'
import AnalysisPanel from './components/panels/AnalysisPanel'
import LotSelector from './components/panels/LotSelector'
import DemoProgress from './components/panels/DemoProgress'
import CausalFlowPanel from './components/panels/CausalFlowPanel'
import { motion, AnimatePresence } from 'framer-motion'

export default function App() {
  const { fetchChambers, fetchRealtimeWafermaps, selectedChamber, activePanel } = useStore()

  useEffect(() => {
    fetchChambers()
    if (selectedChamber) fetchRealtimeWafermaps(selectedChamber)

    const interval = setInterval(async () => {
      await fetchChambers()
      const current = useStore.getState().selectedChamber
      if (current) await fetchRealtimeWafermaps(current)
    }, 2000)
    return () => clearInterval(interval)
  }, [selectedChamber])

  return (
    <div className="min-h-screen bg-bg text-text-primary font-body overflow-x-hidden grid-overlay">
      <Header />

      {/* 3D FAB Command Center */}
      <div className="w-full" style={{ height: '380px' }}>
        <FabScene />
      </div>

      {/* Main Content Grid */}
      <div className="px-4 pb-8 space-y-4">

        <DemoProgress />

        {/* Row 1: Chamber List + Overview */}
        <div className="grid grid-cols-12 gap-4">
          <div className="col-span-3">
            <ChamberList />
          </div>
          <div className="col-span-9">
            <ChamberOverview />
          </div>
        </div>

        {/* Row 2: Sensor Analytics */}
        <SensorAnalytics />

        {/* Row 3: Lot Selector (only when chamber selected) */}
        <AnimatePresence>
          {selectedChamber && (
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -20 }}
            >
              <LotSelector />
            </motion.div>
          )}
        </AnimatePresence>

        {/* Row 4: Wafer + AI Data Flow */}
        <div className="grid grid-cols-12 gap-4">
          <div className="col-span-5">
            <WaferViewer />
          </div>
          <div className="col-span-7">
            <AIDataFlow />
          </div>
        </div>

        {/* Row 5: Analysis Panel (when lot selected) */}
        <AnimatePresence>
          {activePanel === 'analysis' && (
            <motion.div
              initial={{ opacity: 0, scale: 0.97 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.97 }}
              transition={{ duration: 0.3 }}
            >
              <AnalysisPanel />
            </motion.div>
          )}
        </AnimatePresence>

        {/* Row 6: Causal Flow (when analysis available) */}
        <AnimatePresence>
          {activePanel === 'analysis' && (
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              transition={{ duration: 0.3, delay: 0.1 }}
            >
              <CausalFlowPanel />
            </motion.div>
          )}
        </AnimatePresence>

        {/* Row 7: Streaming Report */}
        <StreamingReport />
      </div>
    </div>
  )
}
