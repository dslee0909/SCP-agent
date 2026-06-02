import { motion } from 'framer-motion';
import { caseColor } from '../utils/format';

const copy = {
  CASE_0: 'Sensors normal / wafer normal',
  CASE_1: 'Sensor anomaly + wafer defect',
  CASE_2: 'Sensors normal + wafer defect',
  CASE_3: 'Sensor anomaly + wafer normal',
};

export default function CaseDetectionPanel({ caseName }) {
  const name = caseName || 'STANDBY';
  const color = caseColor[caseName] || '#00D4FF';
  return (
    <motion.div
      key={name}
      initial={{ opacity: 0, scale: 0.94, rotateX: -12 }}
      animate={{ opacity: 1, scale: 1, rotateX: 0 }}
      className="scanline rounded-lg border p-4"
      style={{ borderColor: `${color}80`, background: `linear-gradient(135deg, ${color}18, rgba(15,23,42,0.92))` }}
    >
      <div className="text-[10px] uppercase tracking-[0.24em] text-slate-400">Case Detection</div>
      <div className="mt-2 font-mono text-4xl font-black tracking-normal text-white" style={{ textShadow: `0 0 24px ${color}` }}>
        {name}
      </div>
      <div className="mt-2 text-sm text-slate-300">{copy[caseName] || 'Awaiting multi-agent reasoning'}</div>
    </motion.div>
  );
}
