import React from 'react';

export default function HeatLegend() {
  const steps = [
    { label: '< 28°C', color: '#3b82f6' },
    { label: '28 - 32°C', color: '#06b6d4' },
    { label: '32 - 35°C', color: '#10b981' },
    { label: '35 - 38°C', color: '#f59e0b' },
    { label: '38 - 42°C', color: '#ef4444' },
    { label: '> 42°C', color: '#991b1b' }
  ];

  return (
    <div className="p-3 bg-slate-900/95 backdrop-blur border border-slate-700/80 rounded-lg shadow-xl text-xs select-none">
      <div className="font-semibold text-slate-200 mb-2 flex items-center justify-between">
        <span>Predicted LST (°C)</span>
        <span className="text-[10px] text-slate-400 font-mono">Heat Scale</span>
      </div>
      <div className="flex items-center gap-1.5 mb-1.5">
        {steps.map((s, idx) => (
          <div
            key={idx}
            className="w-7 h-2.5 rounded-sm"
            style={{ backgroundColor: s.color }}
            title={s.label}
          />
        ))}
      </div>
      <div className="flex items-center justify-between text-[10px] text-slate-400">
        <span>Cool (&lt;28°C)</span>
        <span>Extreme (&gt;42°C)</span>
      </div>
    </div>
  );
}
