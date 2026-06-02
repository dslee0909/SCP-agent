export const statusColor = {
  normal: '#10B981',
  warning: '#F59E0B',
  anomaly: '#EF4444',
  critical: '#EF4444',
};

export const caseColor = {
  CASE_0: '#10B981',
  CASE_1: '#EF4444',
  CASE_2: '#F59E0B',
  CASE_3: '#00D4FF',
};

export function pct(value, digits = 1) {
  const number = Number(value || 0) * 100;
  return `${number.toFixed(digits)}%`;
}

export function compactNumber(value) {
  return new Intl.NumberFormat('en-US').format(Number(value || 0));
}

export function normalizeSensorPayload(payload) {
  if (!payload) return [];
  if (Array.isArray(payload)) return payload;
  if (Array.isArray(payload.points)) return payload.points;
  if (Array.isArray(payload.data)) return payload.data;
  const timestamps = payload.timestamp || payload.timestamps || [];
  if (Array.isArray(timestamps)) {
    return timestamps.map((timestamp, index) => ({
      timestamp,
      'RF Power': payload['RF Power']?.[index] ?? payload.rf_power?.[index],
      Pressure: payload.Pressure?.[index] ?? payload.pressure?.[index],
      'Gas Flow': payload['Gas Flow']?.[index] ?? payload.gas_flow?.[index],
      Temperature: payload.Temperature?.[index] ?? payload.temperature?.[index],
    }));
  }
  return [];
}
