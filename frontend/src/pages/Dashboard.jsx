import React, { useState, useEffect } from 'react';
import Navbar from '../components/Navbar';
import StatCard from '../components/StatCard';
import { dashboardAPI } from '../services/api';
import {
  Thermometer,
  Layers,
  Flame,
  Award,
  TrendingUp,
  MapPin,
  Cpu,
  ArrowRight,
  ShieldAlert
} from 'lucide-react';
import { Link } from 'react-router-dom';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  LineChart,
  Line,
  Legend
} from 'recharts';

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    dashboardAPI.getOverview()
      .then((res) => {
        if (res.data.success) {
          setData(res.data);
        }
      })
      .catch((err) => console.error('Failed to load dashboard:', err))
      .finally(() => setLoading(false));
  }, []);

  const metrics = data?.metrics || {
    total_observations: 3584448,
    average_predicted_lst: 36.85,
    maximum_predicted_lst: 48.95,
    minimum_predicted_lst: 24.12,
    catboost_r2: 0.8903,
    catboost_mae: 1.4776,
    physics_only_r2: 0.5428,
    total_wards: 15,
    prediction_year: 2025
  };

  const regionalData = data?.regional_distribution || [
    { region_id: 'R1', name: 'R1 (NW)', mean_lst: 34.62, observed_2024: 33.91, anomaly: 0.71 },
    { region_id: 'R2', name: 'R2 (N)', mean_lst: 36.14, observed_2024: 35.30, anomaly: 0.84 },
    { region_id: 'R3', name: 'R3 (Core)', mean_lst: 37.28, observed_2024: 36.21, anomaly: 1.07 },
    { region_id: 'R4', name: 'R4 (NE)', mean_lst: 36.85, observed_2024: 35.98, anomaly: 0.87 },
    { region_id: 'R5', name: 'R5 (W)', mean_lst: 33.92, observed_2024: 33.25, anomaly: 0.67 },
    { region_id: 'R6', name: 'R6 (SW)', mean_lst: 35.45, observed_2024: 34.72, anomaly: 0.73 },
    { region_id: 'R7', name: 'R7 (SE)', mean_lst: 36.95, observed_2024: 35.92, anomaly: 1.03 },
    { region_id: 'R8', name: 'R8 (S)', mean_lst: 35.51, observed_2024: 34.80, anomaly: 0.71 }
  ];

  const historicalTrends = [
    { year: 2020, observed_lst: 33.82, predicted_lst: null },
    { year: 2021, observed_lst: 34.25, predicted_lst: null },
    { year: 2022, observed_lst: 34.90, predicted_lst: null },
    { year: 2023, observed_lst: 35.41, predicted_lst: null },
    { year: 2024, observed_lst: 35.85, predicted_lst: null },
    { year: 2025, observed_lst: null, predicted_lst: 36.85 }
  ];

  return (
    <div className="flex-1 flex flex-col min-h-screen bg-slate-900">
      <Navbar title="Pune Urban Heat Executive Dashboard" />

      <main className="p-6 space-y-6 max-w-7xl mx-auto w-full">
        {/* Top Banner Alert */}
        <div className="p-4 rounded-xl bg-gradient-to-r from-orange-500/15 via-amber-500/10 to-transparent border border-orange-500/30 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-lg bg-orange-500/20 text-orange-400">
              <Flame className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-white">Pune 2025 Heat Forecast Model Ready</h3>
              <p className="text-xs text-slate-300">
                Operating on 3.58M historical records (2020–2024). Predicted city-wide mean LST: <strong className="text-orange-400 font-mono">36.85°C</strong> (+0.85°C anomaly over 2024).
              </p>
            </div>
          </div>
          <Link
            to="/map"
            className="px-4 py-2 rounded-lg bg-orange-500 hover:bg-orange-600 text-white text-xs font-medium flex items-center gap-1.5 transition-colors shrink-0"
          >
            Explore Heat Map <ArrowRight className="w-4 h-4" />
          </Link>
        </div>

        {/* 4 Primary Stats Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard
            title="City-Wide Mean LST"
            value={metrics.average_predicted_lst}
            unit="°C"
            subtitle="Physics Ts_phys + CatBoost residual"
            trend="+0.85°C vs 2024"
            icon={Thermometer}
            color="orange"
          />
          <StatCard
            title="Maximum Thermal Hotspot"
            value={metrics.maximum_predicted_lst}
            unit="°C"
            subtitle="Core urban wards (Kasba / Hadapsar)"
            trend="Peak summer daytime"
            icon={Flame}
            color="rose"
          />
          <StatCard
            title="Model Accuracy (R²)"
            value="0.8903"
            unit=""
            subtitle="MAE: 1.48°C (vs Physics-only R²: 0.54)"
            trend="+64% error reduction"
            icon={Award}
            color="emerald"
          />
          <StatCard
            title="Total Geospatial Points"
            value={(metrics.total_observations / 1000000).toFixed(2)}
            unit="M"
            subtitle="15 Municipal Administrative Wards"
            trend="91 Parquet attributes"
            icon={Layers}
            color="blue"
          />
        </div>

        {/* Charts Row */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Regional LST Comparison */}
          <div className="p-5 rounded-xl bg-slate-950/70 border border-slate-800 flex flex-col justify-between">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-sm font-semibold text-white">Regional 2025 Forecast LST vs 2024 Observed</h3>
                <p className="text-xs text-slate-400">Spatial breakdown across Pune 8-region analysis grid (R1–R8)</p>
              </div>
              <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-300">°C</span>
            </div>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={regionalData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="region_id" stroke="#64748b" tick={{ fontSize: 11 }} />
                  <YAxis domain={[30, 40]} stroke="#64748b" tick={{ fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '0.5rem', fontSize: '12px' }}
                  />
                  <Bar dataKey="observed_2024" name="2024 Observed LST" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="mean_lst" name="2025 Forecast LST" fill="#f97316" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Historical Trend Curve */}
          <div className="p-5 rounded-xl bg-slate-950/70 border border-slate-800 flex flex-col justify-between">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-sm font-semibold text-white">Pune Urban Heat Trajectory (2020–2025)</h3>
                <p className="text-xs text-slate-400">Mean daytime summer Land Surface Temperature trend</p>
              </div>
              <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-orange-500/20 text-orange-400">
                +0.61°C/yr Trend
              </span>
            </div>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={historicalTrends} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="year" stroke="#64748b" tick={{ fontSize: 11 }} />
                  <YAxis domain={[32, 38]} stroke="#64748b" tick={{ fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '0.5rem', fontSize: '12px' }}
                  />
                  <Line
                    type="monotone"
                    dataKey="observed_lst"
                    name="Historical Observed LST (°C)"
                    stroke="#38bdf8"
                    strokeWidth={2.5}
                    dot={{ fill: '#38bdf8', r: 4 }}
                  />
                  <Line
                    type="monotone"
                    dataKey="predicted_lst"
                    name="2025 AI Forecast (°C)"
                    stroke="#f97316"
                    strokeWidth={2.5}
                    strokeDasharray="4 4"
                    dot={{ fill: '#f97316', r: 5 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        {/* Priority Hotspot Wards Table */}
        <div className="p-5 rounded-xl bg-slate-950/70 border border-slate-800">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <ShieldAlert className="w-4 h-4 text-rose-400" />
                Critical Thermal Hotspots & Mitigation Priority
              </h3>
              <p className="text-xs text-slate-400">High-vulnerability sectors requiring immediate urban greening and cool roofs</p>
            </div>
            <Link to="/recommendations" className="text-xs text-orange-400 hover:text-orange-300 font-medium">
              View All 15 Wards →
            </Link>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs text-slate-300">
              <thead className="bg-slate-900 text-slate-400 uppercase text-[10px] font-semibold tracking-wider">
                <tr>
                  <th className="py-2.5 px-3">Region</th>
                  <th className="py-2.5 px-3">Target Wards</th>
                  <th className="py-2.5 px-3">Mean LST</th>
                  <th className="py-2.5 px-3">Anomaly</th>
                  <th className="py-2.5 px-3">Primary Driver</th>
                  <th className="py-2.5 px-3">Priority Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800 font-medium">
                <tr className="hover:bg-slate-900/50">
                  <td className="py-2.5 px-3 font-mono text-orange-400 font-bold">R3</td>
                  <td className="py-2.5 px-3">Kasba-Vishrambaug, Shivajinagar</td>
                  <td className="py-2.5 px-3 font-mono text-white">37.28°C</td>
                  <td className="py-2.5 px-3 text-rose-400 font-mono">+1.07°C</td>
                  <td className="py-2.5 px-3 text-slate-400">High building volume density, low tree canopy</td>
                  <td className="py-2.5 px-3 text-emerald-400">Cool Roof coatings & street shading</td>
                </tr>
                <tr className="hover:bg-slate-900/50">
                  <td className="py-2.5 px-3 font-mono text-orange-400 font-bold">R7</td>
                  <td className="py-2.5 px-3">Hadapsar, Bhavani Peth</td>
                  <td className="py-2.5 px-3 font-mono text-white">36.95°C</td>
                  <td className="py-2.5 px-3 text-rose-400 font-mono">+1.03°C</td>
                  <td className="py-2.5 px-3 text-slate-400">High impervious fraction (asphalt verges)</td>
                  <td className="py-2.5 px-3 text-emerald-400">Permeable pavements & urban forestry</td>
                </tr>
                <tr className="hover:bg-slate-900/50">
                  <td className="py-2.5 px-3 font-mono text-orange-400 font-bold">R4</td>
                  <td className="py-2.5 px-3">Yerawda - Sangamwadi, Nagar Rd</td>
                  <td className="py-2.5 px-3 font-mono text-white">36.85°C</td>
                  <td className="py-2.5 px-3 text-rose-400 font-mono">+0.87°C</td>
                  <td className="py-2.5 px-3 text-slate-400">Industrial built surface, vegetation deficit</td>
                  <td className="py-2.5 px-3 text-emerald-400">Mula-Mutha riparian buffer rejuvenation</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </main>
    </div>
  );
}
