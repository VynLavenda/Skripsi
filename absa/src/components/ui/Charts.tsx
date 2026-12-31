import type { ReactNode } from 'react';

interface DonutChartProps {
  segments: { label: string; value: number; color: string }[];
  size?: number;
  thickness?: number;
  centerLabel?: string;
  centerValue?: string;
}

export function DonutChart({ segments, size = 160, thickness = 24, centerLabel, centerValue }: DonutChartProps) {
  const total = segments.reduce((s, seg) => s + seg.value, 0);
  const radius = (size - thickness) / 2;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;

  return (
    <div className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="#f1f5f9"
          strokeWidth={thickness}
        />
        {segments.map((seg, i) => {
          const length = (seg.value / total) * circumference;
          const circle = (
            <circle
              key={i}
              cx={size / 2}
              cy={size / 2}
              r={radius}
              fill="none"
              stroke={seg.color}
              strokeWidth={thickness}
              strokeDasharray={`${length} ${circumference - length}`}
              strokeDashoffset={-offset}
              strokeLinecap="round"
              style={{ transition: 'stroke-dasharray 0.6s ease-out' }}
            />
          );
          offset += length;
          return circle;
        })}
      </svg>
      {(centerLabel || centerValue) && (
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          {centerValue && <span className="text-xl font-bold text-slate-800">{centerValue}</span>}
          {centerLabel && <span className="text-xs text-slate-400">{centerLabel}</span>}
        </div>
      )}
    </div>
  );
}

interface BarChartProps {
  data: { label: string; value: number; color?: string }[];
  max?: number;
  height?: number;
  showValues?: boolean;
  formatValue?: (v: number) => string;
}

export function BarChart({ data, max, height = 200, showValues = true, formatValue }: BarChartProps) {
  const maxVal = max ?? Math.max(...data.map(d => d.value));
  return (
    <div className="flex items-end gap-2" style={{ height }}>
      {data.map((d, i) => (
        <div key={i} className="flex-1 flex flex-col items-center gap-2 h-full justify-end">
          {showValues && (
            <span className="text-xs font-medium text-slate-600">
              {formatValue ? formatValue(d.value) : d.value}
            </span>
          )}
          <div
            className={`w-full rounded-t-md grow-bar ${d.color ?? 'bg-blue-500'}`}
            style={{ height: `${(d.value / maxVal) * (height - 28)}px` }}
          />
          <span className="text-[10px] text-slate-400 text-center truncate w-full" title={d.label}>{d.label}</span>
        </div>
      ))}
    </div>
  );
}

interface LineChartProps {
  series: { name: string; color: string; data: { x: number; y: number }[] }[];
  width?: number;
  height?: number;
  yLabel?: string;
  xLabel?: string;
}

export function LineChart({ series, width = 600, height = 240, yLabel, xLabel }: LineChartProps) {
  const padding = { top: 20, right: 20, bottom: 30, left: 40 };
  const chartW = width - padding.left - padding.right;
  const chartH = height - padding.top - padding.bottom;

  const allY = series.flatMap(s => s.data.map(d => d.y));
  const allX = series.flatMap(s => s.data.map(d => d.x));
  const minY = 0;
  const maxY = Math.max(...allY) * 1.1;
  const minX = Math.min(...allX);
  const maxX = Math.max(...allX);

  const scaleX = (x: number) => padding.left + ((x - minX) / (maxX - minX)) * chartW;
  const scaleY = (y: number) => padding.top + chartH - ((y - minY) / (maxY - minY)) * chartH;

  const gridLines = [0, 0.25, 0.5, 0.75, 1].map(t => minY + t * (maxY - minY));

  return (
    <svg width="100%" viewBox={`0 0 ${width} ${height}`} className="overflow-visible">
      {gridLines.map((gy, i) => (
        <g key={i}>
          <line
            x1={padding.left}
            y1={scaleY(gy)}
            x2={width - padding.right}
            y2={scaleY(gy)}
            stroke="#f1f5f9"
            strokeWidth={1}
          />
          <text x={padding.left - 8} y={scaleY(gy) + 4} textAnchor="end" className="text-[10px] fill-slate-400">
            {gy.toFixed(2)}
          </text>
        </g>
      ))}
      {series.map((s, si) => {
        const path = s.data.map((d, i) => `${i === 0 ? 'M' : 'L'} ${scaleX(d.x)} ${scaleY(d.y)}`).join(' ');
        return (
          <g key={si}>
            <path d={path} fill="none" stroke={s.color} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
            {s.data.length <= 30 && s.data.map((d, i) => (
              <circle key={i} cx={scaleX(d.x)} cy={scaleY(d.y)} r={2} fill={s.color} opacity={0.6} />
            ))}
          </g>
        );
      })}
      {yLabel && <text x={12} y={height / 2} textAnchor="middle" transform={`rotate(-90 12 ${height / 2})`} className="text-[10px] fill-slate-400">{yLabel}</text>}
      {xLabel && <text x={width / 2} y={height - 4} textAnchor="middle" className="text-[10px] fill-slate-400">{xLabel}</text>}
    </svg>
  );
}

interface HeatmapProps {
  rows: { label: string; values: { label: string; value: number }[] }[];
  colorScale?: (v: number) => string;
  formatValue?: (v: number) => string;
}

export function Heatmap({ rows, colorScale, formatValue }: HeatmapProps) {
  const defaultScale = (v: number) => {
    if (v >= 0.85) return 'bg-emerald-500 text-white';
    if (v >= 0.75) return 'bg-emerald-300 text-emerald-900';
    if (v >= 0.65) return 'bg-amber-300 text-amber-900';
    if (v >= 0.55) return 'bg-orange-300 text-orange-900';
    return 'bg-rose-300 text-rose-900';
  };
  const scale = colorScale ?? defaultScale;
  const fmt = formatValue ?? ((v: number) => v.toFixed(2));

  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse">
        <thead>
          <tr>
            <th className="text-left text-xs font-medium text-slate-400 px-3 py-2"></th>
            {rows[0]?.values.map((v, i) => (
              <th key={i} className="text-center text-xs font-medium text-slate-500 px-3 py-2 capitalize">{v.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, ri) => (
            <tr key={ri}>
              <td className="text-xs font-medium text-slate-600 px-3 py-2 whitespace-nowrap">{row.label}</td>
              {row.values.map((v, i) => (
                <td key={i} className="px-1 py-1">
                  <div className={`text-center text-xs font-medium rounded-md py-2 ${scale(v.value)}`}>
                    {fmt(v.value)}
                  </div>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

interface GroupedBarChartProps {
  groups: { label: string; bars: { label: string; value: number; color: string }[] }[];
  height?: number;
  formatValue?: (v: number) => string;
}

export function GroupedBarChart({ groups, height = 260, formatValue }: GroupedBarChartProps) {
  const allValues = groups.flatMap(g => g.bars.map(b => b.value));
  const maxVal = Math.max(...allValues) * 1.1;
  const barWidth = 14;
  const groupWidth = groups[0].bars.length * (barWidth + 4) + 16;

  return (
    <div className="overflow-x-auto">
      <div className="flex items-end gap-4" style={{ height, minWidth: groups.length * groupWidth }}>
        {groups.map((group, gi) => (
          <div key={gi} className="flex flex-col items-center h-full justify-end" style={{ minWidth: groupWidth }}>
            <div className="flex items-end gap-1 flex-1">
              {group.bars.map((bar, bi) => (
                <div key={bi} className="flex flex-col items-center justify-end h-full">
                  <span className="text-[9px] text-slate-500 mb-0.5">{formatValue ? formatValue(bar.value) : bar.value}</span>
                  <div
                    className={`rounded-t ${bar.color} grow-bar`}
                    style={{ width: barWidth, height: `${(bar.value / maxVal) * (height - 40)}px` }}
                  />
                </div>
              ))}
            </div>
            <span className="text-[10px] text-slate-400 mt-1 text-center truncate w-full" title={group.label}>{group.label}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

interface LegendProps {
  items: { label: string; color: string }[];
}

export function Legend({ items }: LegendProps) {
  return (
    <div className="flex flex-wrap gap-3">
      {items.map((item, i) => (
        <div key={i} className="flex items-center gap-1.5">
          <div className={`w-3 h-3 rounded-sm ${item.color}`} />
          <span className="text-xs text-slate-500">{item.label}</span>
        </div>
      ))}
    </div>
  );
}

export function StatCard({ icon, label, value, sublabel, color = 'text-blue-600' }: { icon: ReactNode; label: string; value: string; sublabel?: string; color?: string }) {
  return (
    <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
      <div className="flex items-center justify-between mb-2">
        <span className="text-xs font-medium text-slate-400">{label}</span>
        <span className={color}>{icon}</span>
      </div>
      <div className="text-2xl font-bold text-slate-800">{value}</div>
      {sublabel && <div className="text-xs text-slate-400 mt-0.5">{sublabel}</div>}
    </div>
  );
}
