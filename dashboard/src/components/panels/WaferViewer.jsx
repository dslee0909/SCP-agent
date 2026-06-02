import React, { useRef, useMemo, Suspense } from 'react'
import { Canvas, useFrame } from '@react-three/fiber'
import { useStore } from '../../stores/useStore'
import * as THREE from 'three'

function WaferMesh({ defectType, confidence }) {
  const groupRef = useRef()
  const edgeRef = useRef()

  const defectColor = useMemo(() => {
    const map = {
      'Edge-Ring': '#EF4444', 'Edge-Loc': '#F59E0B', 'Loc. Cluster': '#F59E0B',
      'Center': '#EF4444', 'Donut': '#F59E0B', 'Scratch': '#EF4444',
      'near-full': '#EF4444', 'Random': '#F59E0B', 'none': '#10B981',
    }
    return map[defectType] || '#10B981'
  }, [defectType])

  useFrame((state) => {
    if (groupRef.current) groupRef.current.rotation.y += 0.008
    if (edgeRef.current?.material) {
      edgeRef.current.material.emissiveIntensity = 0.5 + Math.sin(state.clock.elapsedTime * 2) * 0.2
    }
  })

  return (
    <group ref={groupRef}>
      <mesh>
        <cylinderGeometry args={[1.8, 1.8, 0.08, 64]} />
        <meshStandardMaterial color="#1a1a2e" metalness={0.9} roughness={0.1} />
      </mesh>
      <mesh ref={edgeRef}>
        <torusGeometry args={[1.8, 0.04, 16, 100]} />
        <meshStandardMaterial color={defectColor} emissive={defectColor} emissiveIntensity={0.5} metalness={0.5} roughness={0.3} />
      </mesh>
      {[0.4, 0.8, 1.2, 1.6].map((r, i) => (
        <mesh key={i} position={[0, 0.05, 0]}>
          <torusGeometry args={[r, 0.005, 8, 64]} />
          <meshBasicMaterial color="#00D4FF" transparent opacity={0.15} />
        </mesh>
      ))}
      {[0, Math.PI / 4, Math.PI / 2, (3 * Math.PI) / 4].map((angle, i) => (
        <mesh key={`cross-${i}`} rotation={[0, angle, 0]} position={[0, 0.05, 0]}>
          <boxGeometry args={[3.6, 0.005, 0.005]} />
          <meshBasicMaterial color="#00D4FF" transparent opacity={0.1} />
        </mesh>
      ))}
      {defectType && defectType !== 'none' && (
        <mesh position={[0, 0.06, 0]}>
          <cylinderGeometry args={[0.3, 0.3, 0.01, 32]} />
          <meshStandardMaterial color={defectColor} emissive={defectColor} emissiveIntensity={0.8} transparent opacity={0.6} />
        </mesh>
      )}
    </group>
  )
}

function DefectProbBar({ label, value, maxVal }) {
  const pct = Math.round((value / (maxVal || 1)) * 100)
  const isTop = value === maxVal
  return (
    <div className="flex items-center gap-2">
      <span className={`font-mono text-[9px] w-20 truncate ${isTop ? 'text-accent-blue' : 'text-text-muted'}`}>{label}</span>
      <div className="flex-1 h-1.5 bg-bg/50 rounded-full overflow-hidden">
        <div className="h-full rounded-full transition-all duration-1000" style={{ width: `${pct}%`, background: isTop ? '#00D4FF' : '#334155' }} />
      </div>
      <span className={`font-mono text-[9px] w-8 text-right ${isTop ? 'text-accent-blue' : 'text-text-muted'}`}>
        {(value * 100).toFixed(0)}%
      </span>
    </div>
  )
}

export default function WaferViewer() {
  const { analysisResult, selectedChamber, selectedLot } = useStore()
  const vision = analysisResult?.vision_result
  const allProbs = vision?.all_probs
  const maxProb = allProbs ? Math.max(...Object.values(allProbs)) : 1

  return (
    <div className="panel-glass rounded-lg p-4 relative corner-bracket" style={{ minHeight: '320px' }}>
      <p className="section-header">웨이퍼 시각화</p>

      <div className="grid grid-cols-2 gap-3 h-full">
        <div className="relative rounded overflow-hidden bg-bg/50" style={{ height: '240px' }}>
          <Canvas camera={{ position: [0, 2, 4], fov: 45 }}>
            <ambientLight intensity={0.4} />
            <pointLight position={[3, 3, 3]} intensity={1} color="#00D4FF" />
            <pointLight position={[-3, -3, 3]} intensity={0.5} color="#7C3AED" />
            <Suspense fallback={null}>
              <WaferMesh defectType={vision?.defect_type} confidence={vision?.confidence} />
            </Suspense>
          </Canvas>

          {vision && (
            <div className="absolute bottom-2 left-2 right-2">
              <div className="bg-bg/80 backdrop-blur rounded px-2 py-1.5 border border-accent-blue/20">
                <div className="flex justify-between items-center">
                  <span className={`font-display text-[11px] font-bold ${vision.defect_type === 'none' ? 'text-normal' : 'text-critical'}`}>
                    {vision.defect_type?.toUpperCase()}
                  </span>
                  <span className="font-mono text-[11px] text-accent-blue">
                    신뢰도 {(vision.confidence * 100).toFixed(1)}%
                  </span>
                </div>
                <p className="font-mono text-[9px] text-text-muted">
                  불량 면적: {((vision.defect_ratio || 0) * 100).toFixed(1)}%
                </p>
              </div>
            </div>
          )}

          {!vision && (
            <div className="absolute inset-0 flex items-center justify-center">
              <div className="text-center">
                <div className="w-12 h-12 rounded-full border border-accent-blue/20 mx-auto mb-2 flex items-center justify-center">
                  <div className="w-6 h-6 rounded-full border border-accent-blue/40" />
                </div>
                <p className="font-mono text-[10px] text-text-muted">
                  {selectedLot ? '분석을 실행하면 표시됩니다' : 'Lot을 선택하세요'}
                </p>
              </div>
            </div>
          )}
        </div>

        <div>
          <p className="font-mono text-[10px] text-text-muted mb-2 tracking-wider">불량 유형별 분류 확률</p>
          {allProbs ? (
            <div className="space-y-1.5">
              {Object.entries(allProbs).sort(([, a], [, b]) => b - a).map(([label, value]) => (
                <DefectProbBar key={label} label={label} value={value} maxVal={maxProb} />
              ))}
            </div>
          ) : (
            <div className="space-y-1.5">
              {['none', 'Edge-Ring', 'Edge-Loc', 'Loc. Cluster', 'Donut', 'Center'].map(label => (
                <div key={label} className="flex items-center gap-2">
                  <span className="font-mono text-[9px] text-text-muted w-20 truncate">{label}</span>
                  <div className="flex-1 h-1.5 bg-bg/30 rounded-full" />
                  <span className="font-mono text-[9px] text-text-muted w-8 text-right">--</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
