import { useEffect, useMemo, useRef } from 'react';
import * as echarts from 'echarts';
import { Activity } from 'lucide-react';
import { useDashboardStore } from '../stores/dashboardStore';
import { normalizeSensorPayload } from '../utils/format';

const sensors = [
  { key: 'RF Power', color: '#00D4FF' },
  { key: 'Pressure', color: '#7C3AED' },
  { key: 'Gas Flow', color: '#10B981' },
  { key: 'Temperature', color: '#F59E0B' },
];

export default function SensorAnalytics() {
  const chartRef = useRef(null);
  const instanceRef = useRef(null);
  const payload = useDashboardStore((state) => state.sensors);
  const chamberId = useDashboardStore((state) => state.selectedChamberId);
  const rows = useMemo(() => normalizeSensorPayload(payload), [payload]);

  useEffect(() => {
    if (!chartRef.current) return undefined;
    instanceRef.current = echarts.init(chartRef.current, null, { renderer: 'canvas' });
    const resize = () => instanceRef.current?.resize();
    window.addEventListener('resize', resize);
    return () => {
      window.removeEventListener('resize', resize);
      instanceRef.current?.dispose();
      instanceRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (!instanceRef.current) return;
    const x = rows.map((row, index) => row.timestamp || index);
    const anomalyBands = rows
      .map((row, index) => (row.anomaly ? index : -1))
      .filter((index) => index >= 0)
      .slice(0, 1)
      .map((index) => [{ xAxis: x[index] }, { xAxis: x[Math.min(rows.length - 1, index + 12)] }]);

    instanceRef.current.setOption({
      backgroundColor: 'transparent',
      animationDuration: 900,
      grid: { left: 42, right: 28, top: 50, bottom: 52 },
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'rgba(5, 8, 22, 0.94)',
        borderColor: '#00D4FF66',
        textStyle: { color: '#E2E8F0' },
      },
      legend: {
        top: 8,
        textStyle: { color: '#94A3B8' },
        icon: 'roundRect',
      },
      dataZoom: [
        { type: 'inside', throttle: 40 },
        { type: 'slider', height: 18, bottom: 16, borderColor: '#1E293B', fillerColor: 'rgba(0,212,255,0.18)', textStyle: { color: '#64748B' } },
      ],
      xAxis: {
        type: 'category',
        boundaryGap: false,
        data: x,
        axisLine: { lineStyle: { color: '#334155' } },
        axisLabel: { color: '#64748B', formatter: (value) => String(value).slice(11, 16) || value },
      },
      yAxis: {
        type: 'value',
        splitLine: { lineStyle: { color: 'rgba(148,163,184,0.10)' } },
        axisLabel: { color: '#64748B' },
      },
      series: sensors.map((sensor, idx) => ({
        name: sensor.key,
        type: 'line',
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 2.4, color: sensor.color },
        areaStyle: { opacity: 0.08, color: sensor.color },
        emphasis: { focus: 'series' },
        data: rows.map((row) => Number(row[sensor.key] ?? row[sensor.key.toLowerCase()] ?? 0).toFixed(3)),
        markArea: idx === 0 ? { itemStyle: { color: 'rgba(239,68,68,0.12)' }, data: anomalyBands } : undefined,
        markLine:
          idx === 0
            ? {
                symbol: 'none',
                label: { color: '#F59E0B', formatter: 'drift watch' },
                lineStyle: { color: '#F59E0B', type: 'dashed' },
                data: [{ yAxis: rows.length ? Math.max(...rows.map((row) => Number(row[sensor.key] || 0))) * 0.96 : 0 }],
              }
            : undefined,
      })),
    });
  }, [rows]);

  return (
    <section className="panel rounded-lg p-4">
      <div className="mb-2 flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold text-white">Real-Time Sensor Analytics</h2>
          <p className="text-xs text-slate-500">{chamberId} process telemetry | zoomable FDC traces</p>
        </div>
        <Activity className="h-5 w-5 text-cyan" />
      </div>
      <div ref={chartRef} className="h-[330px] w-full" />
    </section>
  );
}
