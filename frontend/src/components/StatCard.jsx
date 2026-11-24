import React from 'react';

export default function StatCard({ title, value, unit, subtitle, icon: Icon, trend, color = 'orange' }) {
  const colorMap = {
    orange: 'from-orange-500/10 to-amber-500/5 text-orange-400 border-orange-500/20',
    rose: 'from-rose-500/10 to-pink-500/5 text-rose-400 border-rose-500/20',
    emerald: 'from-emerald-500/10 to-teal-500/5 text-emerald-400 border-emerald-500/20',
    blue: 'from-blue-500/10 to-cyan-500/5 text-blue-400 border-blue-500/20'
  };

  return (
    <div className={`p-5 rounded-xl bg-gradient-to-br ${colorMap[color] || colorMap.orange} bg-slate-900 border backdrop-blur flex flex-col justify-between shadow-sm`}>
      <div className="flex items-start justify-between">
        <span className="text-xs font-medium text-slate-400 uppercase tracking-wider">{title}</span>
        {Icon && (
          <div className="p-2 rounded-lg bg-slate-800/80 border border-slate-700/50">
            <Icon className="w-4 h-4" />
          </div>
        )}
      </div>

      <div className="mt-3">
        <div className="flex items-baseline gap-1.5">
          <span className="text-2xl font-bold tracking-tight text-white font-mono">{value}</span>
          {unit && <span className="text-xs font-semibold text-slate-400">{unit}</span>}
        </div>
        {subtitle && <p className="text-[11px] text-slate-400 mt-1 font-medium">{subtitle}</p>}
      </div>

      {trend && (
        <div className="mt-3 pt-2.5 border-t border-slate-800/60 flex items-center justify-between text-[11px]">
          <span className="text-slate-400">Baseline comparison</span>
          <span className={trend.startsWith('+') ? 'text-rose-400 font-semibold' : 'text-emerald-400 font-semibold'}>
            {trend}
          </span>
        </div>
      )}
    </div>
  );
}
