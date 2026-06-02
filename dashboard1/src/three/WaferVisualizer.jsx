import { OrbitControls, Text } from '@react-three/drei';
import { Canvas, useFrame } from '@react-three/fiber';
import { Bloom, EffectComposer } from '@react-three/postprocessing';
import { useEffect, useMemo, useRef, useState } from 'react';
import * as THREE from 'three';
import { waferMapUrl } from '../services/api';

export default function WaferVisualizer({ chamberId, waferId, gradcam }) {
  return (
    <Canvas camera={{ position: [0, 2.8, 5.2], fov: 45 }} dpr={[1, 1.6]}>
      <color attach="background" args={['#030712']} />
      <ambientLight intensity={0.7} />
      <pointLight position={[3, 4, 3]} intensity={2.4} color="#00D4FF" />
      <pointLight position={[-4, 2, -2]} intensity={1.2} color="#7C3AED" />
      <WaferMesh chamberId={chamberId} waferId={waferId} />
      <GradCamHologram gradcam={gradcam} />
      <Text position={[0, -1.72, 0]} fontSize={0.16} color="#94A3B8" anchorX="center">
        Raw Wafer Surface
      </Text>
      <Text position={[2.15, -1.72, 0]} fontSize={0.16} color="#94A3B8" anchorX="center">
        Grad-CAM Hologram
      </Text>
      <OrbitControls enableDamping minDistance={3.4} maxDistance={8} />
      <EffectComposer>
        <Bloom intensity={0.8} luminanceThreshold={0.2} />
      </EffectComposer>
    </Canvas>
  );
}

function WaferMesh({ chamberId, waferId }) {
  const ref = useRef(null);
  const url = waferMapUrl(chamberId, waferId);
  const [texture, setTexture] = useState(() => {
    const initial = new THREE.CanvasTexture(makeFallbackCanvas());
    initial.colorSpace = THREE.SRGBColorSpace;
    return initial;
  });

  useEffect(() => {
    const fallback = new THREE.CanvasTexture(makeFallbackCanvas());
    fallback.colorSpace = THREE.SRGBColorSpace;
    if (!url) {
      setTexture(fallback);
      return undefined;
    }
    let cancelled = false;
    new THREE.TextureLoader().load(
      url,
      (loaded) => {
        if (cancelled) return;
        loaded.colorSpace = THREE.SRGBColorSpace;
        setTexture(loaded);
      },
      undefined,
      () => {
        if (!cancelled) setTexture(fallback);
      },
    );
    return () => {
      cancelled = true;
    };
  }, [url]);

  useFrame(({ clock }) => {
    if (!ref.current) return;
    ref.current.rotation.z = clock.elapsedTime * 0.18;
    ref.current.rotation.x = -0.85 + Math.sin(clock.elapsedTime * 0.7) * 0.04;
  });

  return (
    <group position={[-1.25, 0, 0]}>
      <mesh ref={ref} rotation={[-0.85, 0, 0]}>
        <cylinderGeometry args={[1.35, 1.35, 0.08, 128]} />
        <meshStandardMaterial map={texture} metalness={0.55} roughness={0.22} emissive="#07111f" emissiveIntensity={0.18} />
      </mesh>
      <mesh rotation={[-0.85, 0, 0]} position={[0, 0.006, 0]}>
        <torusGeometry args={[1.35, 0.025, 8, 128]} />
        <meshBasicMaterial color="#00D4FF" transparent opacity={0.9} />
      </mesh>
    </group>
  );
}

function GradCamHologram({ gradcam }) {
  const ref = useRef(null);
  const texture = useMemo(() => makeHeatmapTexture(gradcam), [gradcam]);

  useFrame(({ clock }) => {
    if (!ref.current) return;
    ref.current.rotation.z = -clock.elapsedTime * 0.1;
    ref.current.material.opacity = 0.56 + Math.sin(clock.elapsedTime * 2.2) * 0.12;
  });

  return (
    <group position={[1.45, 0, 0]}>
      <mesh ref={ref} rotation={[-0.85, 0, 0]}>
        <circleGeometry args={[1.28, 128]} />
        <meshBasicMaterial map={texture} transparent opacity={0.62} side={THREE.DoubleSide} blending={THREE.AdditiveBlending} />
      </mesh>
      <mesh rotation={[-0.85, 0, 0]}>
        <torusGeometry args={[1.29, 0.018, 8, 128]} />
        <meshBasicMaterial color="#7C3AED" transparent opacity={0.8} />
      </mesh>
    </group>
  );
}

function makeFallbackCanvas() {
  const canvas = document.createElement('canvas');
  canvas.width = 256;
  canvas.height = 256;
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = '#0f172a';
  ctx.fillRect(0, 0, 256, 256);
  for (let y = 0; y < 26; y += 1) {
    for (let x = 0; x < 26; x += 1) {
      const dx = x - 13;
      const dy = y - 13;
      const inside = Math.sqrt(dx * dx + dy * dy) < 12.4;
      if (!inside) continue;
      const ring = Math.sqrt(dx * dx + dy * dy) > 9.5;
      ctx.fillStyle = ring && x > 15 ? '#ef4444' : '#1d4ed8';
      ctx.fillRect(x * 9.8 + 2, y * 9.8 + 2, 8, 8);
    }
  }
  return canvas;
}

function makeHeatmapTexture(gradcam) {
  const canvas = document.createElement('canvas');
  canvas.width = 256;
  canvas.height = 256;
  const ctx = canvas.getContext('2d');
  const rows = Array.isArray(gradcam) && gradcam.length ? gradcam : Array.from({ length: 32 }, (_, y) =>
    Array.from({ length: 32 }, (_, x) => Math.max(0, 1 - Math.hypot(x - 21, y - 16) / 17)),
  );
  const h = rows.length;
  const w = rows[0]?.length || 1;
  for (let y = 0; y < h; y += 1) {
    for (let x = 0; x < w; x += 1) {
      const v = Number(rows[y][x] || 0);
      ctx.fillStyle = heatColor(v);
      ctx.globalAlpha = Math.min(0.92, 0.15 + v * 0.8);
      ctx.fillRect((x / w) * 256, (y / h) * 256, 256 / w + 1, 256 / h + 1);
    }
  }
  ctx.globalAlpha = 1;
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

function heatColor(v) {
  if (v > 0.75) return '#ef4444';
  if (v > 0.48) return '#facc15';
  if (v > 0.24) return '#22c55e';
  return '#00d4ff';
}
