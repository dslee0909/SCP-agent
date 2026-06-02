const API_BASE = '';

const fallbackChambers = {
  'CH-01': {
    chamber_id: 'CH-01',
    status: 'anomaly',
    defect_rate: 0.142,
    top_defect: 'Edge-Ring',
    lots_since_pm: 87,
    anomalies: [{ sensor_name: 'RF Power', value: 165.2, zscore: 3.1, level: 'critical', baseline: 155.0 }],
    drift_sensors: [{ sensor_name: 'RF Power', direction: '상승', slope: 0.12 }],
    summary: 'CH-01 | RF Power CRITICAL (Z-score: 3.1)',
  },
  'CH-02': {
    chamber_id: 'CH-02',
    status: 'warning',
    defect_rate: 0.071,
    top_defect: 'Loc. Cluster',
    lots_since_pm: 63,
    anomalies: [{ sensor_name: 'Pressure', value: 2.8, zscore: 2.4, level: 'warning', baseline: 2.3 }],
    drift_sensors: [{ sensor_name: 'Pressure', direction: '상승', slope: 0.08 }],
    summary: 'CH-02 | Pressure WARNING (Z-score: 2.4)',
  },
  'CH-03': {
    chamber_id: 'CH-03',
    status: 'normal',
    defect_rate: 0.018,
    top_defect: 'none',
    lots_since_pm: 22,
    anomalies: [],
    drift_sensors: [],
    summary: 'CH-03 | Stable process window',
  },
  'CH-04': {
    chamber_id: 'CH-04',
    status: 'normal',
    defect_rate: 0.024,
    top_defect: 'Random',
    lots_since_pm: 35,
    anomalies: [],
    drift_sensors: [{ sensor_name: 'Gas Flow', direction: '하락', slope: -0.03 }],
    summary: 'CH-04 | Minor flow drift under watch',
  },
  'CH-05': {
    chamber_id: 'CH-05',
    status: 'warning',
    defect_rate: 0.083,
    top_defect: 'Scratch',
    lots_since_pm: 78,
    anomalies: [{ sensor_name: 'Temperature', value: 64.1, zscore: 2.2, level: 'warning', baseline: 59.5 }],
    drift_sensors: [{ sensor_name: 'Temperature', direction: '상승', slope: 0.06 }],
    summary: 'CH-05 | Temperature drift near control limit',
  },
  'CH-06': {
    chamber_id: 'CH-06',
    status: 'normal',
    defect_rate: 0.012,
    top_defect: 'none',
    lots_since_pm: 11,
    anomalies: [],
    drift_sensors: [],
    summary: 'CH-06 | Nominal',
  },
};

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function request(path, options) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options?.headers || {}) },
    ...options,
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

export async function getChambers() {
  try {
    return await request('/api/chambers');
  } catch {
    await sleep(250);
    return fallbackChambers;
  }
}

export async function getLots(chamberId) {
  try {
    return await request(`/api/chamber/${encodeURIComponent(chamberId)}/lots`);
  } catch {
    return Array.from({ length: 8 }, (_, i) => ({
      lot_id: `LOT-${String(54 + i).padStart(4, '0')}`,
      wafer_id: `LOT-${String(54 + i).padStart(4, '0')}-W${String((i % 5) + 1).padStart(2, '0')}`,
      timestamp: `2026-01-${String(4 + i).padStart(2, '0')} 08:00:00`,
    }));
  }
}

export async function getSensors(chamberId) {
  try {
    return await request(`/api/chamber/${encodeURIComponent(chamberId)}/sensors`);
  } catch {
    const seed = chamberId.split('').reduce((sum, char) => sum + char.charCodeAt(0), 0);
    const points = Array.from({ length: 72 }, (_, i) => {
      const t = new Date(Date.UTC(2026, 0, 4, 0, i * 10)).toISOString();
      const drift = chamberId === 'CH-01' ? i * 0.11 : chamberId === 'CH-02' ? i * 0.05 : 0;
      return {
        timestamp: t,
        'RF Power': 153 + Math.sin(i / 5 + seed) * 4 + drift,
        Pressure: 2.25 + Math.cos(i / 8 + seed) * 0.14 + (chamberId === 'CH-02' ? i * 0.006 : 0),
        'Gas Flow': 82 + Math.sin(i / 7) * 3 - (chamberId === 'CH-04' ? i * 0.04 : 0),
        Temperature: 58 + Math.sin(i / 9 + 1) * 1.8 + (chamberId === 'CH-05' ? i * 0.05 : 0),
        anomaly: i > 51 && (chamberId === 'CH-01' || chamberId === 'CH-02'),
      };
    });
    return { chamber_id: chamberId, points };
  }
}

export async function analyzeWafer({ chamberId, lotId, waferId }) {
  try {
    return await request('/api/analyze', {
      method: 'POST',
      body: JSON.stringify({ chamber_id: chamberId, lot_id: lotId, wafer_id: waferId }),
    });
  } catch {
    await sleep(900);
    return {
      chamber_id: chamberId,
      wafer_id: waferId,
      timestamp: '2026-01-04 08:00:00',
      case: chamberId === 'CH-01' ? 'CASE_1' : chamberId === 'CH-02' ? 'CASE_2' : 'CASE_0',
      fdc_result: {
        status: chamberId === 'CH-01' ? 'warning' : 'normal',
        anomalies: fallbackChambers[chamberId]?.anomalies || [],
        drift_sensors: fallbackChambers[chamberId]?.drift_sensors || [],
        lots_since_pm: fallbackChambers[chamberId]?.lots_since_pm || 0,
        summary: fallbackChambers[chamberId]?.summary || 'Nominal',
      },
      vision_result: {
        defect_type: fallbackChambers[chamberId]?.top_defect || 'none',
        confidence: chamberId === 'CH-01' ? 0.9123 : 0.742,
        defect_ratio: fallbackChambers[chamberId]?.defect_rate || 0.01,
        top2_class: 'Edge-Loc',
        top2_conf: 0.0512,
        all_probs: { none: 0.01, 'Edge-Ring': 0.91, 'Edge-Loc': 0.05 },
        gradcam: Array.from({ length: 32 }, (_, y) =>
          Array.from({ length: 32 }, (_, x) => {
            const dx = x - 20;
            const dy = y - 16;
            return Math.max(0, 1 - Math.sqrt(dx * dx + dy * dy) / 18);
          }),
        ),
      },
      llm_report:
        '1. 상황 요약: RF Power 상승과 Edge-Ring 결함 증가가 동시에 관측되었습니다.\n2. 추정 원인: 플라즈마 균일도 저하 또는 챔버 벽면 상태 변화 가능성이 높습니다.\n3. 영향 분석: 다음 Lot에서 외곽부 결함률이 추가 상승할 위험이 있습니다.\n4. 권고 조치: RF 매칭 네트워크 점검, 챔버 클리닝, PM 이력 확인을 권장합니다.\n5. 긴급도: 높음',
    };
  }
}

export async function streamAnalysis({ chamberId, lotId, waferId, onToken }) {
  try {
    const res = await fetch('/api/analyze/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ chamber_id: chamberId, lot_id: lotId, wafer_id: waferId }),
    });
    if (!res.ok || !res.body) throw new Error('stream unavailable');
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      const chunk = decoder.decode(value, { stream: true });
      chunk
        .split('\n')
        .map((line) => line.replace(/^data:\s?/, ''))
        .filter(Boolean)
        .forEach(onToken);
    }
  } catch {
    const text =
      'Situation Summary: 센서 이상과 웨이퍼 결함 패턴이 동시 발생했습니다.\nRoot Cause: RF Power 드리프트로 인한 플라즈마 균일도 저하 가능성이 높습니다.\nImpact Analysis: Edge-Ring 결함이 다음 Lot까지 확산될 수 있습니다.\nRecommended Action: 챔버 클리닝, RF 매칭 네트워크 점검, PM 이력 대조를 수행하십시오.\nUrgency: HIGH';
    for (const token of text.split(/(\s+)/)) {
      await sleep(28);
      onToken(token);
    }
  }
}

export function waferMapUrl(chamberId, waferId) {
  if (!chamberId || !waferId) return '';
  return `/api/wafermap/${encodeURIComponent(chamberId)}/${encodeURIComponent(waferId)}`;
}
