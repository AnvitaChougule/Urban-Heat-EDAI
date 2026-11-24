import React, { useState, useEffect } from 'react';
import Navbar from '../components/Navbar';
import StatCard from '../components/StatCard';
import { dashboardAPI, v6API } from '../services/api';
import { Thermometer, Layers, Flame, Award, ArrowRight, ShieldAlert, Users } from 'lucide-react';
import { Link } from 'react-router-dom';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, LineChart, Line, Legend, ErrorBar
} from 'recharts';
import { fmt, fmtInt, Loading } from '../components/V6Common';

const tip = { contentStyle: { backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '0.5rem', fontSize: '12px' } };

export default function Dashboard() {
  const [overview, setOverview] = useState(null);
  const [h, setH] = useState(null);          // v6 2025 out-of-sample results (cv_predictions.parquet)
  const [trends, setTrends] = useState(null);
  const [hs, setHs] = useState(null);
  const [drivers, setDrivers] = useState(null);
  const [plan, setPlan] = useState(null);

  useEffect(() => {
    dashboardAPI.getOverview().then((r) => setOverview(r.data)).catch(() => {});
    v6API.getHoldout2025().then((r) => setH(r.data)).catch(() => setH({ available: false }));
    v6API.getTrends().then((r) => setTrends(r.data)).catch(() => {});
    v6API.getHeatStress('Pre-Monsoon').then((r) => setHs(r.data)).catch(() => {});
    v6API.getDrivers().then((r) => setDrivers(r.data)).catch(() => {});
    v6API.getPlan().then((r) => setPlan(r.data)).catch(() => {});
  }, []);

  const m = h?.metrics || {};
  const city = trends?.city;
  const lst2024 = city?.by_year?.find((y) => y.year === 2024)?.LST;
  const lst2025 = city?.by_year?.find((y) => y.year === 2025)?.LST;

  // Regional chart: 2024 measured, 2025 measured, 2025 v6 predicted (with 80 % range)
  const regional = (h?.by_region || []).map((r) => ({
    ...r,
    err: r.predicted_lo80_C != null ? [r.predicted_2025_C - r.predicted_lo80_C, r.predicted_hi80_C - r.predicted_2025_C] : [0, 0]
  }));

  // Trajectory: measured city LST per year (same season basis every year) + v6 prediction for 2025
  // v6 2025 value on the SAME season basis as the measured line (equal weight per season present every year)
  const basisSeasons = (h?.by_season || []).filter((s) => (trends?.season_basis || []).includes(s.season));
  const v6Basis = basisSeasons.length ? basisSeasons.reduce((a, s) => a + s.predicted.mean, 0) / basisSeasons.length : null;
  const trajectory = (city?.by_year || []).map((y) => ({
    year: y.year, measured: y.LST,
    v6_predicted: y.year === 2025 ? v6Basis : null
  }));
  const yVals = trajectory.flatMap((t) => [t.measured, t.v6_predicted]).filter((v) => v != null);
  const yDom = yVals.length ? [Math.floor(Math.min(...yVals) - 1), Math.ceil(Math.max(...yVals) + 1)] : ['auto', 'auto'];

  // Priority table: regions ranked by residents in persistent Pre-Monsoon hotspots
  const driverOf = (rid) => drivers?.by_region?.find((d) => d.region_id === rid);
  const planOf = (rid) => plan?.by_region?.find((p) => p.region_id === rid);
  const h25Of = (rid) => h?.by_region?.find((r) => r.region_id === rid);
  const priority = (hs?.regions || []).slice(0, 4);

  const totalRows = overview?.metrics?.total_observations;

  return (
    <div className="flex-1 flex flex-col min-h-screen bg-slate-900">
      <Navbar title="Pune Urban Heat Executive Dashboard" />

      <main className="p-6 space-y-6 max-w-7xl mx-auto w-full">
        <div className="p-4 rounded-xl bg-gradient-to-r from-orange-500/15 via-amber-500/10 to-transparent border border-orange-500/30 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-lg bg-orange-500/20 text-orange-400"><Flame className="w-5 h-5" /></div>
            <div>
              <h3 className="text-sm font-semibold text-white">2025 land-surface temperature — v6 physics-informed model (out-of-sample)</h3>
              <p className="text-xs text-slate-300">
                {h?.available ? (
                  <>Predicted city mean <strong className="text-orange-400 font-mono">{fmt(h.predicted.mean, 2)}°C</strong> vs measured{' '}
                  <strong className="text-sky-300 font-mono">{fmt(h.measured.mean, 2)}°C</strong> across {h.n_dates} Landsat dates of 2025;
                  the model never saw 2025. {lst2024 != null && lst2025 != null && <>Measured change vs 2024: <strong className="font-mono">{fmt(lst2025 - lst2024, 2, true)}°C</strong>.</>}</>
                ) : h ? 'cv_predictions.parquet not found — 2025 out-of-sample results unavailable.' : 'Loading…'}
              </p>
            </div>
          </div>
          <Link to="/map" className="px-4 py-2 rounded-lg bg-orange-500 hover:bg-orange-600 text-white text-xs font-medium flex items-center gap-1.5 transition-colors shrink-0">
            Explore Heat Map <ArrowRight className="w-4 h-4" />
          </Link>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard title="2025 City Mean LST" value={fmt(h?.predicted?.mean, 2)} unit="°C" icon={Thermometer} color="orange"
            subtitle={`v6 predicted · measured ${fmt(h?.measured?.mean, 2)}°C`}
            trend={lst2024 != null && lst2025 != null ? `${fmt(lst2025 - lst2024, 2, true)}°C measured vs 2024` : undefined} />
          <StatCard title="Hottest 10 % (P90)" value={fmt(h?.predicted?.P90, 1)} unit="°C" icon={Flame} color="rose"
            subtitle={`measured ${fmt(h?.measured?.P90, 1)}°C · surface temp at ~10:30`}
            trend={city?.LST_slope_per_year != null ? `${fmt(city.LST_slope_per_year, 2, true)}°C/yr trend (Theil–Sen)` : undefined} />
          <StatCard title="Model Accuracy (R²)" value={fmt(m.R2, 3)} icon={Award} color="emerald"
            subtitle={`MAE ${fmt(m.MAE, 2)}°C · RMSE ${fmt(m.RMSE, 2)}°C · 2025 hold-out`}
            trend={h?.strict_spatio_temporal ? `strict test R² ${fmt(h.strict_spatio_temporal.metrics.R2, 3)}` : undefined} />
          <StatCard title="Satellite Observations" value={totalRows ? (totalRows / 1e6).toFixed(2) : '—'} unit="M" icon={Layers} color="blue"
            subtitle={`${fmtInt(h?.n_cells)} cells of 100 m · 2020–2025`}
            trend={hs?.by_season ? `${fmtInt(hs.by_season.find((s) => s.season === 'Pre-Monsoon')?.people)} people in hotspots` : undefined} />
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="p-5 rounded-xl bg-slate-950/70 border border-slate-800">
            <div className="mb-4">
              <h3 className="text-sm font-semibold text-white">Regional LST: 2024 measured, 2025 measured, 2025 v6 predicted</h3>
              <p className="text-xs text-slate-400">Mean over all clear Landsat dates; whiskers = 80 % prediction range</p>
            </div>
            <div className="h-64 w-full">
              {!h ? <Loading /> : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={regional} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="region_id" stroke="#64748b" tick={{ fontSize: 11 }} />
                    <YAxis domain={['dataMin - 3', 'dataMax + 3']} stroke="#64748b" tick={{ fontSize: 11 }} tickFormatter={(v) => Math.round(v)} />
                    <Tooltip {...tip} formatter={(v) => (Array.isArray(v) ? null : `${fmt(v, 2)}°C`)} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar dataKey="measured_2024_C" name="2024 measured" fill="#64748b" radius={[3, 3, 0, 0]} />
                    <Bar dataKey="measured_2025_C" name="2025 measured" fill="#3b82f6" radius={[3, 3, 0, 0]} />
                    <Bar dataKey="predicted_2025_C" name="2025 v6 predicted" fill="#f97316" radius={[3, 3, 0, 0]}>
                      <ErrorBar dataKey="err" width={3} stroke="#fdba74" />
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              )}
            </div>
          </div>

          <div className="p-5 rounded-xl bg-slate-950/70 border border-slate-800">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-sm font-semibold text-white">Pune heat trajectory (2020–2025, measured)</h3>
                <p className="text-xs text-slate-400">Equal-weight mean of the seasons observed every year ({trends?.season_basis?.join(', ') || '…'})</p>
              </div>
              {city?.LST_slope_per_year != null && (
                <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-orange-500/20 text-orange-400">
                  {fmt(city.LST_slope_per_year, 2, true)}°C/yr Theil–Sen
                </span>
              )}
            </div>
            <div className="h-64 w-full">
              {!trends ? <Loading /> : (
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={trajectory} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="year" stroke="#64748b" tick={{ fontSize: 11 }} />
                    <YAxis domain={yDom} stroke="#64748b" tick={{ fontSize: 11 }} />
                    <Tooltip {...tip} formatter={(v) => `${fmt(v, 2)}°C`} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Line type="monotone" dataKey="measured" name="Measured LST" stroke="#38bdf8" strokeWidth={2.5} dot={{ fill: '#38bdf8', r: 4 }} />
                    <Line type="monotone" dataKey="v6_predicted" name="2025 v6 predicted (same seasons)" stroke="#f97316" strokeWidth={0} dot={{ fill: '#f97316', r: 6 }} />
                  </LineChart>
                </ResponsiveContainer>
              )}
            </div>
            {city?.LST_year_jumps?.length > 0 && (
              <p className="text-[10px] text-amber-300 mt-2">
                Year-to-year jumps &gt; 2 °C flagged: {city.LST_year_jumps.map((j) => `${j.from}→${j.to} ${fmt(j.change, 1, true)}°C`).join(', ')} — check dates / season mix.
              </p>
            )}
          </div>
        </div>

        <div className="p-5 rounded-xl bg-slate-950/70 border border-slate-800">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <ShieldAlert className="w-4 h-4 text-rose-400" />
                Priority regions — most residents in persistent Pre-Monsoon hotspots
              </h3>
              <p className="text-xs text-slate-400">Exposure from Getis-Ord Gi* hotspots × WorldPop; driver vs tree-covered reference cells; plan at the chosen budget</p>
            </div>
            <Link to="/hotspots" className="text-xs text-orange-400 hover:text-orange-300 font-medium">All regions →</Link>
          </div>
          {!hs ? <Loading /> : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs text-slate-300">
                <thead className="bg-slate-900 text-slate-400 uppercase text-[10px] font-semibold tracking-wider">
                  <tr>
                    <th className="py-2.5 px-3">Region</th>
                    <th className="py-2.5 px-3 text-right"><Users className="inline w-3 h-3" /> In hotspots</th>
                    <th className="py-2.5 px-3 text-right">2025 LST (measured / v6)</th>
                    <th className="py-2.5 px-3">Largest warming driver</th>
                    <th className="py-2.5 px-3">Optimised plan (main option)</th>
                    <th className="py-2.5 px-3 text-right">Plan ΔLST / resident</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800 font-medium">
                  {priority.map((r) => {
                    const d = driverOf(r.region_id);
                    const dg = d?.groups?.find((g) => g.group === d.largest_warming_group);
                    const p = planOf(r.region_id);
                    const y = h25Of(r.region_id);
                    return (
                      <tr key={r.region_id} className="hover:bg-slate-900/50">
                        <td className="py-2.5 px-3 font-mono text-orange-400 font-bold">{r.label}</td>
                        <td className="py-2.5 px-3 text-right font-mono text-white">{fmtInt(r.people_in_hotspots)} <span className="text-slate-500">({fmt(r['share_of_region_people_%'], 1)}%)</span></td>
                        <td className="py-2.5 px-3 text-right font-mono">{fmt(y?.measured_2025_C, 1)} / {fmt(y?.predicted_2025_C, 1)}°C</td>
                        <td className="py-2.5 px-3 text-slate-300">{d?.largest_warming_group || '—'}{dg && <span className="text-rose-400 font-mono"> {fmt(dg.mean_C, 2, true)}°C</span>}</td>
                        <td className="py-2.5 px-3 text-emerald-400">{p?.mix?.[0] ? `${p.mix[0].option} (${fmtInt(p.mix[0].cells)} cells)` : '—'}</td>
                        <td className="py-2.5 px-3 text-right font-mono text-sky-300">{p ? `${fmt(p.pop_weighted_dLST_C, 2, true)}°C` : '—'}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <p className="text-[10px] text-slate-500">
          All temperatures are Landsat land-surface temperature at ~10:30, not air temperature. The earlier CatBoost “2025 forecast”
          (Prediction Engine) replays 2024’s weather and is kept for comparison only.
        </p>
      </main>
    </div>
  );
}
