import { Html, OrbitControls, Stars } from '@react-three/drei';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { Bloom, EffectComposer } from '@react-three/postprocessing';
import { useMemo, useRef, useState } from 'react';
import * as THREE from 'three';
import { useDashboardStore } from '../stores/dashboardStore';
import { statusColor } from '../utils/format';

export default function FabCommandCenter() {
  const chambers = useDashboardStore((state) => state.chambers);
  const selected = useDashboardStore((state) => state.selectedChamberId);
  const selectChamber = useDashboardStore((state) => state.selectChamber);
  const items = Object.values(chambers);

  return (
    <div className="relative h-full w-full">
      <div className="pointer-events-none absolute left-4 top-4 z-10">
        <h2 className="text-lg font-semibold text-white">3D FAB Command Center</h2>
        <p className="text-xs text-slate-400">Click chamber module to focus camera and bind dashboard context</p>
      </div>
      <Canvas camera={{ position: [0, 7, 13], fov: 48 }} dpr={[1, 1.7]}>
        <color attach="background" args={['#050816']} />
        <fog attach="fog" args={['#050816', 14, 34]} />
        <ambientLight intensity={0.45} />
        <pointLight position={[0, 8, 2]} intensity={2.2} color="#00D4FF" />
        <pointLight position={[-8, 5, -6]} intensity={1.2} color="#7C3AED" />
        <Stars radius={60} depth={24} count={900} factor={3} fade speed={0.45} />
        <GridFloor />
        <Particles />
        <CameraRig selected={selected} chambers={items} />
        {items.map((chamber, index) => (
          <ChamberModule
            key={chamber.chamber_id}
            chamber={chamber}
            index={index}
            count={items.length}
            active={selected === chamber.chamber_id}
            onSelect={() => selectChamber(chamber.chamber_id)}
          />
        ))}
        <OrbitControls enableDamping dampingFactor={0.08} maxPolarAngle={Math.PI / 2.08} minDistance={5} maxDistance={22} />
        <EffectComposer>
          <Bloom intensity={1.15} luminanceThreshold={0.18} luminanceSmoothing={0.6} />
        </EffectComposer>
      </Canvas>
    </div>
  );
}

function GridFloor() {
  return (
    <group>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -1.25, 0]}>
        <planeGeometry args={[34, 22, 1, 1]} />
        <meshStandardMaterial color="#07101f" metalness={0.2} roughness={0.55} />
      </mesh>
      <gridHelper args={[34, 34, '#00D4FF', '#172554']} position={[0, -1.22, 0]} />
    </group>
  );
}

function ChamberModule({ chamber, index, count, active, onSelect }) {
  const ref = useRef(null);
  const [hovered, setHovered] = useState(false);
  const angle = (index / Math.max(1, count)) * Math.PI * 2;
  const radius = count > 4 ? 5.2 : 3.8;
  const position = [Math.cos(angle) * radius, 0, Math.sin(angle) * radius];
  const color = statusColor[chamber.status] || statusColor.normal;

  useFrame(({ clock }) => {
    if (!ref.current) return;
    ref.current.position.y = Math.sin(clock.elapsedTime * 1.4 + index) * 0.14;
    ref.current.rotation.y += 0.003;
    const target = active || hovered ? 1.18 : 1;
    ref.current.scale.lerp(new THREE.Vector3(target, target, target), 0.08);
  });

  return (
    <group ref={ref} position={position} onClick={onSelect} onPointerOver={() => setHovered(true)} onPointerOut={() => setHovered(false)}>
      <mesh>
        <boxGeometry args={[1.35, 0.72, 1.35]} />
        <meshStandardMaterial color="#0F172A" emissive={color} emissiveIntensity={active ? 0.34 : 0.18} metalness={0.72} roughness={0.28} />
      </mesh>
      <mesh position={[0, 0.46, 0]}>
        <cylinderGeometry args={[0.72, 0.82, 0.2, 8]} />
        <meshStandardMaterial color="#111827" emissive={color} emissiveIntensity={hovered ? 0.55 : 0.28} metalness={0.8} roughness={0.2} />
      </mesh>
      <mesh position={[0, 0.61, 0]}>
        <torusGeometry args={[0.62, 0.025, 8, 48]} />
        <meshBasicMaterial color={color} />
      </mesh>
      <pointLight color={color} intensity={active ? 2.8 : 1.1} distance={4.5} />
      <Html distanceFactor={10} position={[0, 1.15, 0]} center>
        <div className="rounded border border-cyan/30 bg-slate-950/80 px-2 py-1 text-center font-mono text-[10px] text-white shadow-glow">
          <div>{chamber.chamber_id}</div>
          <div style={{ color }} className="uppercase">
            {chamber.status}
          </div>
        </div>
      </Html>
    </group>
  );
}

function CameraRig({ selected, chambers }) {
  const { camera } = useThree();
  const target = useMemo(() => {
    const index = chambers.findIndex((item) => item.chamber_id === selected);
    if (index < 0) return new THREE.Vector3(0, 7, 13);
    const angle = (index / Math.max(1, chambers.length)) * Math.PI * 2;
    const radius = chambers.length > 4 ? 5.2 : 3.8;
    return new THREE.Vector3(Math.cos(angle) * radius * 1.2, 3.1, Math.sin(angle) * radius * 1.2 + 5.2);
  }, [selected, chambers]);

  useFrame(() => {
    camera.position.lerp(target, 0.025);
    camera.lookAt(0, 0, 0);
  });
  return null;
}

function Particles() {
  const points = useRef(null);
  const geometry = useMemo(() => {
    const geo = new THREE.BufferGeometry();
    const positions = new Float32Array(420 * 3);
    for (let i = 0; i < 420; i += 1) {
      positions[i * 3] = (Math.random() - 0.5) * 24;
      positions[i * 3 + 1] = Math.random() * 9 - 1;
      positions[i * 3 + 2] = (Math.random() - 0.5) * 18;
    }
    geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    return geo;
  }, []);

  useFrame(({ clock }) => {
    if (points.current) points.current.rotation.y = clock.elapsedTime * 0.025;
  });

  return (
    <points ref={points} geometry={geometry}>
      <pointsMaterial color="#00D4FF" size={0.028} transparent opacity={0.7} />
    </points>
  );
}
