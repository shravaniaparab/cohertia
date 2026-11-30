import React from 'react';
import { SkillHistoryPoint } from '../types';

interface TrackRadarProps {
  trackCoverage: Record<string, { coverage: number; primary_owner_name?: string }>;
  size?: number;
}

export const TrackRadar: React.FC<TrackRadarProps> = ({ trackCoverage, size = 220 }) => {
  const entries = Object.entries(trackCoverage);
  if (entries.length < 3) return null;

  const cx = size / 2;
  const cy = size / 2;
  const r = size * 0.34;
  const n = entries.length;

  const pt = (idx: number, val: number) => {
    const angle = (Math.PI * 2 * idx) / n - Math.PI / 2;
    return [cx + Math.cos(angle) * r * val, cy + Math.sin(angle) * r * val];
  };

  const rings = [0.25, 0.5, 0.75, 1.0];
  const polyPoints = entries
    .map(([, v], idx) => pt(idx, Math.max(0.08, v.coverage)).join(','))
    .join(' ');

  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} style={{ overflow: 'visible' }}>
      {rings.map((ring) => (
        <polygon
          key={ring}
          points={entries.map((_, idx) => pt(idx, ring).join(',')).join(' ')}
          fill="none"
          stroke="rgba(148,163,184,0.18)"
          strokeWidth={1}
        />
      ))}
      {entries.map(([label], idx) => {
        const [x2, y2] = pt(idx, 1.0);
        const [lx, ly] = pt(idx, 1.24);
        return (
          <g key={label}>
            <line x1={cx} y1={cy} x2={x2} y2={y2} stroke="rgba(148,163,184,0.2)" strokeWidth={1} />
            <text
              x={lx}
              y={ly}
              textAnchor="middle"
              dominantBaseline="middle"
              fill="#cbd5e1"
              fontSize="10"
              fontWeight={600}
            >
              {label.replace('_', '/')}
            </text>
          </g>
        );
      })}
      <polygon
        points={polyPoints}
        fill="rgba(99, 102, 241, 0.28)"
        stroke="#818cf8"
        strokeWidth={2}
      />
      {entries.map(([, v], idx) => {
        const [px, py] = pt(idx, Math.max(0.08, v.coverage));
        return <circle key={idx} cx={px} cy={py} r={3.5} fill="#10b981" />;
      })}
    </svg>
  );
};

export const GrowthTimelineChart: React.FC<{ history: SkillHistoryPoint[] }> = ({ history }) => {
  if (!history || history.length === 0) return null;
  const w = 440;
  const h = 135;
  const pad = 26;
  const xs = history.map((_, i) =>
    history.length === 1 ? w / 2 : pad + (i * (w - pad * 2)) / (history.length - 1)
  );
  const yFromScore = (v: number, max = 5) => h - pad - (Math.min(max, Math.max(0, v)) / max) * (h - pad * 2);

  const skillPts = history.map((pt, i) => `${xs[i]},${yFromScore(pt.avg_verified_level, 5)}`).join(' ');
  const collabPts = history.map((pt, i) => `${xs[i]},${yFromScore(pt.collaboration_score * 5, 5)}`).join(' ');

  return (
    <svg width="100%" viewBox={`0 0 ${w} ${h}`} style={{ display: 'block' }}>
      {[1, 2, 3, 4, 5].map((lv) => {
        const y = yFromScore(lv, 5);
        return (
          <line
            key={lv}
            x1={pad}
            y1={y}
            x2={w - pad}
            y2={y}
            stroke="rgba(148,163,184,0.12)"
            strokeDasharray="3 3"
          />
        );
      })}
      {history.length > 1 && (
        <>
          <polyline fill="none" stroke="#818cf8" strokeWidth="2.5" points={skillPts} />
          <polyline fill="none" stroke="#10b981" strokeWidth="2" strokeDasharray="4 3" points={collabPts} />
        </>
      )}
      {history.map((pt, i) => (
        <g key={i}>
          <circle cx={xs[i]} cy={yFromScore(pt.avg_verified_level, 5)} r={4} fill="#818cf8" />
          <circle cx={xs[i]} cy={yFromScore(pt.collaboration_score * 5, 5)} r={3.5} fill="#10b981" />
          <text x={xs[i]} y={h - 6} textAnchor="middle" fill="#64748b" fontSize="9.5">
            {pt.timestamp}
          </text>
        </g>
      ))}
    </svg>
  );
};
