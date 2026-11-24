import React from 'react';
import { AlertTriangle, Info, Loader2 } from 'lucide-react';

export const REGIONS = ['R1', 'R2', 'R3', 'R4', 'R5', 'R6', 'R7', 'R8'];
export const SEASONS = ['Pre-Monsoon', 'Monsoon', 'Post-Monsoon', 'Winter'];

// Diverging cooling scale: blue = cooler, red = warmer
export function deltaColor(d) {
  if (d === null || d === undefined || Number.isNaN(d)) return '#64748b';
  if (d <= -3) return '#1e3a8a';
  if (d <= -2) return '#1d4ed8';
  if (d <= -1) return '#3b82f6';
  if (d <= -0.5) return '#60a5fa';
  if (d <= -0.1) return '#bfdbfe';
  if (d < 0.1) return '#e2e8f0';
  return '#f87171';
}

export const GROUP_COLORS = {
  'Vegetation': '#22c55e',
  'Surface radiation': '#f59e0b',
  'Land use / land cover': '#ef4444',
  'Water': '#38bdf8',
  'Urban morphology': '#a855f7',
  'Atmosphere': '#94a3b8',
  'Terrain / context': '#a16207',
  'Physics terms (as features)': '#ec4899'
};

export function fmt(v, d = 1, sign = false) {
  if (v === null || v === undefined || Number.isNaN(v)) return '—';
  const n = Number(v);
  if (!Number.isFinite(n)) return '—';
  const s = n.toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d });
  return sign && n > 0 ? `+${s}` : s;
}

export function fmtInt(v) {
  if (v === null || v === undefined || Number.isNaN(v)) return '—';
  return Math.round(Number(v)).toLocaleString();
}

export function Card({ title, subtitle, icon: Icon, children, className = '', right }) {
  return (
    <div className={`bg-slate-900 border border-slate-800 rounded-xl p-5 ${className}`}>
      {(title || right) && (
        <div className="flex items-start justify-between gap-3 mb-4">
          <div>
            {title && (
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                {Icon && <Icon className="w-4 h-4 text-orange-400" />}
                {title}
              </h3>
            )}
            {subtitle && <p className="text-[11px] text-slate-400 mt-1">{subtitle}</p>}
          </div>
          {right}
        </div>
      )}
      {children}
    </div>
  );
}

export function Loading({ label = 'Loading…' }) {
  return (
    <div className="flex items-center justify-center gap-2 py-16 text-slate-400 text-sm">
      <Loader2 className="w-4 h-4 animate-spin text-orange-400" />
      {label}
    </div>
  );
}

export function ErrorBox({ message }) {
  return (
    <div className="flex items-start gap-2 p-4 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs">
      <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
      <span>{message}</span>
    </div>
  );
}

export function Limits({ items, title = 'What these numbers are not' }) {
  if (!items || !items.length) return null;
  return (
    <div className="p-4 rounded-lg bg-amber-500/5 border border-amber-500/20 text-[11px] text-amber-200/90 space-y-1">
      <div className="flex items-center gap-1.5 font-semibold text-amber-300 mb-1">
        <Info className="w-3.5 h-3.5" />
        {title}
      </div>
      {items.map((t, i) => (
        <p key={i}>• {t}</p>
      ))}
    </div>
  );
}

export function Pill({ children, color = 'slate' }) {
  const map = {
    slate: 'bg-slate-800 text-slate-300 border-slate-700',
    emerald: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    rose: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
    amber: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    blue: 'bg-blue-500/15 text-blue-300 border-blue-500/30'
  };
  return <span className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold ${map[color] || map.slate}`}>{children}</span>;
}

export function Table({ columns, rows, dense = false }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-xs">
        <thead>
          <tr className="text-slate-400 border-b border-slate-800">
            {columns.map((c) => (
              <th key={c.key} className={`py-2 px-2 font-medium ${c.align === 'right' ? 'text-right' : 'text-left'}`}>{c.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-b border-slate-800/60 hover:bg-slate-800/30">
              {columns.map((c) => (
                <td key={c.key} className={`${dense ? 'py-1.5' : 'py-2'} px-2 ${c.align === 'right' ? 'text-right font-mono' : ''} text-slate-200`}>
                  {c.render ? c.render(r) : r[c.key] ?? '—'}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export const chartTooltipStyle = {
  contentStyle: { background: '#0f172a', border: '1px solid #334155', borderRadius: 8, fontSize: 12 },
  labelStyle: { color: '#e2e8f0' },
  itemStyle: { color: '#e2e8f0' }
};

export function errMsg(e) {
  return e?.response?.data?.message || e?.response?.data?.detail || e?.message || 'Request failed';
}
