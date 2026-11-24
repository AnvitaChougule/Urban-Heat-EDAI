import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Flame,
  Binary,
  Database,
  Leaf,
  ShieldAlert,
  FileText,
  Cpu,
  User,
  Activity,
  Thermometer,
  Layers,
  TrendingUp,
  FlaskConical,
  Target,
  ShieldCheck
} from 'lucide-react';

const sections = [
  {
    title: 'Analytics & Predictions',
    items: [
      { name: 'Dashboard', path: '/', icon: LayoutDashboard },
      { name: 'Interactive Heat Map', path: '/map', icon: Flame },
      { name: 'Prediction Engine', path: '/predictions', icon: Binary },
      { name: 'Historical Explorer', path: '/explorer', icon: Database },
      { name: 'SHAP Explainability', path: '/shap', icon: Activity }
    ]
  },
  {
    title: 'v6 Heat Stress & Drivers',
    items: [
      { name: 'Hotspots & Exposure', path: '/hotspots', icon: Thermometer },
      { name: 'Heat Drivers (°C)', path: '/drivers', icon: Layers },
      { name: 'Trends & Seasonal Zones', path: '/trends', icon: TrendingUp },
      { name: 'Model Validation', path: '/validation', icon: ShieldCheck }
    ]
  },
  {
    title: 'v6 Scenarios & Planning',
    items: [
      { name: 'Cooling Simulator', path: '/simulator', icon: FlaskConical },
      { name: 'Optimal Plan', path: '/plan', icon: Target }
    ]
  },
  {
    title: 'Intelligence & Policy',
    items: [
      { name: 'Environmental Analysis', path: '/environment', icon: Leaf },
      { name: 'Cooling Strategies', path: '/recommendations', icon: ShieldAlert },
      { name: 'Reports & Export', path: '/reports', icon: FileText },
      { name: 'Model Information', path: '/model-info', icon: Cpu },
      { name: 'User Profile', path: '/profile', icon: User }
    ]
  }
];

export default function Sidebar() {
  return (
    <aside className="w-64 bg-slate-950 border-r border-slate-800 flex flex-col h-screen fixed left-0 top-0 z-30 select-none">
      {/* Brand Header */}
      <div className="h-16 px-5 flex items-center gap-3 border-b border-slate-800 bg-slate-950/80 backdrop-blur">
        <div className="p-2 rounded-lg bg-gradient-to-tr from-orange-600 to-amber-500 text-white shadow-lg shadow-orange-500/20">
          <Flame className="w-5 h-5" />
        </div>
        <div>
          <h1 className="font-bold text-sm tracking-wide text-white flex items-center gap-1.5">
            PUNE HEAT AI
            <span className="text-[10px] uppercase font-semibold px-1.5 py-0.5 rounded bg-orange-500/10 text-orange-400 border border-orange-500/20">
              v6.0
            </span>
          </h1>
          <p className="text-[11px] text-slate-400 font-medium">Climate Mitigation Platform</p>
        </div>
      </div>

      {/* Navigation Links */}
      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {sections.map((sec, si) => (
          <React.Fragment key={sec.title}>
            <div className={`px-3 ${si === 0 ? '' : 'pt-4'} pb-2 text-[10px] font-semibold uppercase tracking-wider text-slate-400`}>
              {sec.title}
            </div>
            {sec.items.map((item) => (
              <NavLink
                key={item.path}
                to={item.path}
                end={item.path === '/'}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2.5 rounded-lg text-xs font-medium transition-all ${
                    isActive
                      ? 'bg-orange-500/15 text-orange-400 border border-orange-500/30 shadow-sm'
                      : 'text-slate-400 hover:text-slate-200 hover:bg-slate-900/80'
                  }`
                }
              >
                <item.icon className="w-4 h-4 shrink-0" />
                <span>{item.name}</span>
              </NavLink>
            ))}
          </React.Fragment>
        ))}
      </nav>

      {/* Footer System Status */}
      <div className="p-3 border-t border-slate-800 bg-slate-900/50 m-2 rounded-lg">
        <div className="flex items-center justify-between text-[11px]">
          <span className="text-slate-400 flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
            ML Engine Online
          </span>
          <span className="text-slate-400 font-mono text-[10px]">FastAPI 8000</span>
        </div>
        <p className="text-[10px] text-slate-400 mt-1 truncate">Energy balance + monotone XGBoost</p>
      </div>
    </aside>
  );
}
