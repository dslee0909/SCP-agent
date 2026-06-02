import React, { useRef, useMemo, useCallback, Suspense } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { OrbitControls, Text, Float } from '@react-three/drei'
import * as THREE from 'three'
import { useStore } from '../../stores/useStore'

const STATUS_COLORS = {
  anomaly: new THREE.Color('#EF4444'),
  warning: new THREE.Color('#F59E0B'),
  normal: new THREE.Color('#10B981'),
}

const CHAMBER_POSITIONS = [
  [-4, 0, -1], [0, 0, -2], [4, 0, -1],
  [-4, 0, 1],  [0, 0, 2],  [4, 0, 1],
]

function ChamberNode({ chamber, position, isSelected, onClick }) {
  const meshRef = useRef()
  const ringRef = useRef()
  const glowRef = useRef()
  const color = STATUS_COLORS[chamber.status] || STATUS_COLORS.normal

  useFrame((state) => {
    if (!meshRef.current) return
    const t = state.clock.elapsedTime
    meshRef.current.rotation.y += 0.005
    meshRef.current.rotation.x = Math.sin(t * 0.5) * 0.05

    if (ringRef.current) {
      ringRef.current.rotation.z += 0.01
      ringRef.current.rotation.x = Math.PI / 2 + Math.sin(t * 0.3) * 0.1
    }

    const pulse = 0.8 + Math.sin(t * 2) * 0.2
    if (glowRef.current?.material) {
      glowRef.current.material.opacity = (isSelected ? 0.4 : 0.15) * pulse
    }

    if (meshRef.current?.material) {
      meshRef.current.material.emissiveIntensity = isSelected
        ? 0.8 + Math.sin(t * 3) * 0.2
        : 0.3 + Math.sin(t * 1.5) * 0.1
    }
  })

  return (
    <group position={position} onClick={onClick}>
      {/* Glow sphere */}
      <mesh ref={glowRef}>
        <sphereGeometry args={[0.9, 16, 16]} />
        <meshBasicMaterial color={color} transparent opacity={0.15} side={THREE.BackSide} />
      </mesh>

      {/* Main body */}
      <Float speed={1.5} rotationIntensity={0.2} floatIntensity={0.3}>
        <mesh ref={meshRef}>
          <octahedronGeometry args={[0.5, 0]} />
          <meshStandardMaterial
            color={color}
            emissive={color}
            emissiveIntensity={0.4}
            metalness={0.8}
            roughness={0.2}
            wireframe={false}
          />
        </mesh>

        {/* Orbit ring */}
        <mesh ref={ringRef} rotation={[Math.PI / 2, 0, 0]}>
          <ringGeometry args={[0.65, 0.7, 64]} />
          <meshBasicMaterial color={color} transparent opacity={0.6} side={THREE.DoubleSide} />
        </mesh>

        {/* Label */}
        <Text
          position={[0, -0.9, 0]}
          fontSize={0.16}
          color={color.getStyle()}
          font={undefined}
          anchorX="center"
          anchorY="middle"
          outlineWidth={0.01}
          outlineColor="#050816"
        >
          {chamber.chamber_id}
        </Text>

        <Text
          position={[0, -1.12, 0]}
          fontSize={0.1}
          color={chamber.status === 'anomaly' ? '#EF4444' : chamber.status === 'warning' ? '#F59E0B' : '#10B981'}
          anchorX="center"
          anchorY="middle"
        >
          {chamber.status.toUpperCase()}
        </Text>

        {/* Defect rate indicator */}
        {chamber.defect_rate > 0.05 && (
          <Text
            position={[0, -1.3, 0]}
            fontSize={0.09}
            color="#94A3B8"
            anchorX="center"
            anchorY="middle"
          >
            {(chamber.defect_rate * 100).toFixed(1)}% DEFECT
          </Text>
        )}
      </Float>
    </group>
  )
}

function GridFloor() {
  return (
    <gridHelper
      args={[20, 20, '#00D4FF', '#0F172A']}
      position={[0, -1.5, 0]}
    />
  )
}

function BackgroundParticles() {
  const count = 200
  const positions = useMemo(() => {
    const pos = new Float32Array(count * 3)
    for (let i = 0; i < count; i++) {
      pos[i * 3] = (Math.random() - 0.5) * 40
      pos[i * 3 + 1] = (Math.random() - 0.5) * 20
      pos[i * 3 + 2] = -10 - Math.random() * 30
    }
    return pos
  }, [])

  const pointsRef = useRef()
  useFrame((state) => {
    if (pointsRef.current) {
      pointsRef.current.rotation.y = state.clock.elapsedTime * 0.01
    }
  })

  return (
    <points ref={pointsRef}>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" count={count} array={positions} itemSize={3} />
      </bufferGeometry>
      <pointsMaterial size={0.04} color="#00D4FF" transparent opacity={0.4} sizeAttenuation />
    </points>
  )
}

function ConnectionLines({ chambers }) {
  const lineRef = useRef()

  const points = useMemo(() => {
    const pts = []
    CHAMBER_POSITIONS.forEach((pos, i) => {
      if (i < CHAMBER_POSITIONS.length - 1) {
        pts.push(new THREE.Vector3(...pos))
        pts.push(new THREE.Vector3(...CHAMBER_POSITIONS[i + 1]))
      }
    })
    return pts
  }, [])

  return (
    <group>
      {points.map((_, i) => {
        if (i % 2 !== 0) return null
        const start = points[i]
        const end = points[i + 1]
        if (!end) return null
        const mid = start.clone().lerp(end, 0.5)
        const dist = start.distanceTo(end)
        return (
          <line key={i}>
            <bufferGeometry>
              <bufferAttribute
                attach="attributes-position"
                count={2}
                array={new Float32Array([start.x, start.y, start.z, end.x, end.y, end.z])}
                itemSize={3}
              />
            </bufferGeometry>
            <lineBasicMaterial color="#00D4FF" transparent opacity={0.08} />
          </line>
        )
      })}
    </group>
  )
}

function SceneContent({ chambers }) {
  const { camera } = useThree()
  const { selectChamber, selectedChamber } = useStore()

  const handleChamberClick = useCallback((chamberId, position) => {
    selectChamber(chamberId)
    // Smooth camera move toward selected chamber
    const target = new THREE.Vector3(position[0], position[1] + 0.5, position[2] + 3)
    // Simple lerp via animation frame
    const startPos = camera.position.clone()
    const startTime = Date.now()
    const duration = 800
    const animate = () => {
      const elapsed = Date.now() - startTime
      const t = Math.min(elapsed / duration, 1)
      const ease = 1 - Math.pow(1 - t, 3)
      camera.position.lerpVectors(startPos, target, ease)
      if (t < 1) requestAnimationFrame(animate)
    }
    animate()
  }, [camera, selectChamber])

  const chamberEntries = Object.values(chambers)

  return (
    <>
      <ambientLight intensity={0.3} />
      <pointLight position={[0, 5, 0]} intensity={0.8} color="#00D4FF" />
      <pointLight position={[-8, 2, -4]} intensity={0.5} color="#7C3AED" />
      <pointLight position={[8, 2, 4]} intensity={0.5} color="#10B981" />

      <BackgroundParticles />
      <GridFloor />
      <ConnectionLines chambers={chamberEntries} />

      {chamberEntries.map((chamber, i) => (
        <ChamberNode
          key={chamber.chamber_id}
          chamber={chamber}
          position={CHAMBER_POSITIONS[i] || [0, 0, 0]}
          isSelected={selectedChamber === chamber.chamber_id}
          onClick={() => handleChamberClick(chamber.chamber_id, CHAMBER_POSITIONS[i] || [0, 0, 0])}
        />
      ))}

      <OrbitControls
        enablePan={false}
        minDistance={4}
        maxDistance={18}
        minPolarAngle={0.3}
        maxPolarAngle={Math.PI / 2}
        dampingFactor={0.05}
        enableDamping
      />
    </>
  )
}

export default function FabScene() {
  const { chambers } = useStore()
  const chamberList = Object.values(chambers)

  if (chamberList.length === 0) {
    return (
      <div className="w-full h-full flex items-center justify-center bg-panel/30 border-b border-accent-blue/10">
        <p className="font-mono text-text-muted text-sm animate-pulse">Initializing FAB Command Center...</p>
      </div>
    )
  }

  return (
    <div className="w-full h-full relative border-b border-accent-blue/10">
      {/* Corner labels */}
      <div className="absolute top-3 left-4 z-10 pointer-events-none">
        <p className="font-display text-[10px] text-accent-blue/50 tracking-[0.3em]">FAB COMMAND CENTER</p>
        <p className="font-mono text-[9px] text-text-muted mt-0.5">CLICK CHAMBER TO SELECT</p>
      </div>
      <div className="absolute top-3 right-4 z-10 pointer-events-none">
        <p className="font-mono text-[9px] text-text-muted tracking-wider">
          {chamberList.length} CHAMBERS ONLINE
        </p>
      </div>

      <Canvas
        camera={{ position: [0, 4, 10], fov: 50 }}
        gl={{ antialias: true, alpha: true }}
        style={{ background: 'transparent' }}
      >
        <Suspense fallback={null}>
          <SceneContent chambers={chambers} />
        </Suspense>
      </Canvas>
    </div>
  )
}
