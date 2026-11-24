import React, { useEffect, useMemo, useState } from 'react';
import Navbar from '../components/Navbar';
import { LineChart, Line, BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Legend, Cell } from 'recharts';
import { TrendingUp, Sun, Snowflake, AlertTriangle } from 'lucide-react';
import { v6API } from '../services/api';
import StatCard from '../components/StatCard';
import { Card, Loading, ErrorBox, Limits, Pill, Table, fmt, fmtInt, chartTooltipStyle, errMsg } from '../components/V6Common';

const REGION_COLORS = ['#ef4444', '#f97316', '#eab308', '#22c55e', '#14b8a6', '#3b82f6', '#a855f7', '#ec4899'];
const METRIC_LABELS = {
  LST: 'LST (°C)', NDVI: 'NDVI', NDBI: 'NDBI', NDWI: 'NDWI (MNDWI)', building_density_pct: 'Building cover (%)',
  tree_cover_pct: 'Tree cover (%)', impervious_pct: 'Impervious (%)', albedo: 'Albedo', air_temp_C: 'Air temp at overpass (°C)'
};

export default function TrendsZones() {
  const [trends, setTrends] = useState(null);
  const [zones, setZones] = useState(null);
  const [year, setYear] = useState(2025);
  const [metric, setMetric] = useState('LST');
  const [err, setErr] = useState(null);

  useEffect(() => {
    v6API.getTrends().then((r) => setTrends(r.data)).catch((e) => setErr(errMsg(e)));
  }, []);
  useEffect(() => {
    setZones(null);
    v6API.getSeasonalZones(year).then((r) => setZones(r.data)).catch((e) => setErr(errMsg(e)));
  }, [year]);

  const regionSeries = useMemo(() => {
    if (!trends?.available) return [];
    return trends.years.map((y) => {
      const o = { year: y };
      trends.regions.forEach((r) => { o[r.region_id] = r[`${metric}_by_year`]?.[String(y)]; });
      return o;
    });
  }, [trends, metric]);

  const c = trends?.city;
  const jumps = trends?.regions?.filter((r) => r.LST_year_jumps?.length) || [];

  return (
    <div className="flex flex-col min-h-screen">
      <Navbar title="Multi-year Trends & Seasonal Hot / Cold Zones" />
      <main className="p-6 space-y-6">
        {err && <ErrorBox message={err} />}
        {!trends && !err && <Loading label="Aggregating six years of satellite rows…" />}

        {trends?.available && (
          <>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <StatCard title="City LST trend (Theil–Sen)" value={fmt(c.LST_slope_per_year, 3, true)} unit="°C / yr" icon={TrendingUp} color="rose"
                subtitle={`least squares: ${fmt(c.LST_linear_slope_per_year, 3, true)} °C / yr`} />
              <StatCard title="Tree cover trend" value={fmt(c.tree_cover_pct_slope_per_year, 3, true)} unit="pp / yr" icon={TrendingUp} color="emerald"
                subtitle={`NDVI ${fmt(c.NDVI_slope_per_year, 4, true)} / yr`} />
              <StatCard title="Persistent hotspots" value={trends.persistent_hotspots.join(', ') || 'none'} icon={Sun} color="orange"
                subtitle={`top 2 hottest in ≥ 60% of ${trends.years.length} years`} />
              <StatCard title="Persistent cool zones" value={trends.persistent_cool_zones.join(', ') || 'none'} icon={Snowflake} color="blue"
                subtitle={`season basis: ${trends.season_basis.join(', ')}`} />
            </div>

            <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
              <Card title="By region over the years" className="xl:col-span-2" icon={TrendingUp}
                subtitle="Equal-weight mean of the seasons present in every year"
                right={
                  <select value={metric} onChange={(e) => setMetric(e.target.value)} className="bg-slate-950 border border-slate-700 rounded px-2 py-1 text-xs text-white">
                    {trends.metrics.map((m) => <option key={m} value={m}>{METRIC_LABELS[m] || m}</option>)}
                  </select>
                }>
                <ResponsiveContainer width="100%" height={320}>
                  <LineChart data={regionSeries}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="year" stroke="#94a3b8" fontSize={11} />
                    <YAxis stroke="#94a3b8" fontSize={11} domain={['auto', 'auto']} />
                    <Tooltip {...chartTooltipStyle} formatter={(v) => fmt(v, metric === 'NDVI' || metric === 'NDBI' || metric === 'NDWI' || metric === 'albedo' ? 3 : 2)} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    {trends.regions.map((r, i) => (
                      <Line key={r.region_id} type="monotone" dataKey={r.region_id} stroke={REGION_COLORS[i % 8]} strokeWidth={r.persistent_hotspot ? 3 : 1.5} dot={{ r: 2 }} />
                    ))}
                  </LineChart>
                </ResponsiveContainer>
              </Card>
              <Card title="City by year" subtitle="LST and air temperature at overpass (°C)">
                <ResponsiveContainer width="100%" height={320}>
                  <LineChart data={c.by_year}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="year" stroke="#94a3b8" fontSize={11} />
                    <YAxis stroke="#94a3b8" fontSize={11} domain={['auto', 'auto']} />
                    <Tooltip {...chartTooltipStyle} formatter={(v) => fmt(v, 2)} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Line type="monotone" dataKey="LST" name="LST" stroke="#f97316" strokeWidth={2} />
                    <Line type="monotone" dataKey="air_temp_C" name="Air temp" stroke="#38bdf8" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </Card>
            </div>

            <Card title="Region trends" subtitle="Theil–Sen slopes (robust to one unusual year)">
              <Table dense rows={trends.regions} columns={[
                { key: 'label', label: 'Region' },
                ...trends.years.map((y) => ({ key: `y${y}`, label: String(y), align: 'right', render: (r) => fmt(r.LST_by_year?.[String(y)], 1) })),
                { key: 'LST_slope_per_year', label: 'LST °C/yr', align: 'right', render: (r) => fmt(r.LST_slope_per_year, 3, true) },
                { key: 'LST_linear_slope_per_year', label: 'OLS °C/yr', align: 'right', render: (r) => fmt(r.LST_linear_slope_per_year, 3, true) },
                { key: 'tree_cover_pct_slope_per_year', label: 'Tree pp/yr', align: 'right', render: (r) => fmt(r.tree_cover_pct_slope_per_year, 2, true) },
                { key: 'lst_trend_direction', label: 'Direction', render: (r) => <Pill color={r.lst_trend_direction === 'warming' ? 'rose' : r.lst_trend_direction === 'cooling' ? 'blue' : 'slate'}>{r.lst_trend_direction}</Pill> },
                { key: 'persist', label: 'Persistent', render: (r) => r.persistent_hotspot ? <Pill color="rose">hotspot</Pill> : r.persistent_cool_zone ? <Pill color="blue">cool zone</Pill> : '—' }
              ]} />
              {(jumps.length > 0 || c.LST_year_jumps?.length > 0) && (
                <div className="mt-3 p-3 rounded-lg bg-amber-500/5 border border-amber-500/20 text-[11px] text-amber-200 space-y-1">
                  <div className="flex items-center gap-1.5 font-semibold text-amber-300"><AlertTriangle className="w-3.5 h-3.5" />Year-to-year LST jumps &gt; 2 °C (check cloud cover, dates and season mix before reading as real change)</div>
                  {c.LST_year_jumps?.length > 0 && <div>City: {c.LST_year_jumps.map((j) => `${j.from}→${j.to} ${fmt(j.change, 2, true)} °C`).join('; ')}</div>}
                  {jumps.map((r) => <div key={r.region_id}>{r.region_id}: {r.LST_year_jumps.map((j) => `${j.from}→${j.to} ${fmt(j.change, 2, true)} °C`).join('; ')}</div>)}
                </div>
              )}
            </Card>
          </>
        )}

        <Card title="Seasonal hot / cold zones" icon={Sun}
          subtitle={zones?.available ? `${zones.year} vs ${zones.previous_year}. Hottest season: ${zones.city.hottest_season} (${fmt(zones.city.hottest_season_mean_LST, 1)} °C); coldest: ${zones.city.coldest_season} (${fmt(zones.city.coldest_season_mean_LST, 1)} °C)` : ''}
          right={
            <select value={year} onChange={(e) => setYear(Number(e.target.value))} className="bg-slate-950 border border-slate-700 rounded px-2 py-1 text-xs text-white">
              {(zones?.years_available || trends?.years || [2020, 2021, 2022, 2023, 2024, 2025]).map((y) => <option key={y} value={y}>{y}</option>)}
            </select>
          }>
          {!zones ? <Loading /> : !zones.available ? <ErrorBox message={zones.reason} /> : (
            <div className="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-3 gap-4">
              {zones.by_season.map((s) => (
                <div key={s.season} className="rounded-lg border border-slate-800 bg-slate-950/40 p-4 space-y-3">
                  <div className="flex items-center justify-between">
                    <h4 className="text-sm font-semibold text-white">{s.season}</h4>
                    {s.hot_cold_spread != null && <Pill>spread {fmt(s.hot_cold_spread, 1)} °C</Pill>}
                  </div>
                  {s.note ? <p className="text-[11px] text-slate-400">{s.note}</p> : (
                    <>
                      <div className="grid grid-cols-2 gap-2 text-[11px]">
                        <div className="p-2 rounded bg-rose-500/10 border border-rose-500/20">
                          <div className="text-rose-300 font-semibold">Hottest {s.hottest.region_id}</div>
                          <div className="font-mono text-white">{fmt(s.hottest.LST_curr, 1)} °C</div>
                          <div className="text-slate-400">vs prev {fmt(s.hottest.LST_change, 2, true)}</div>
                        </div>
                        <div className="p-2 rounded bg-blue-500/10 border border-blue-500/20">
                          <div className="text-blue-300 font-semibold">Coldest {s.coldest.region_id}</div>
                          <div className="font-mono text-white">{fmt(s.coldest.LST_curr, 1)} °C</div>
                          <div className="text-slate-400">vs prev {fmt(s.coldest.LST_change, 2, true)}</div>
                        </div>
                      </div>
                      <ResponsiveContainer width="100%" height={140}>
                        <BarChart data={s.ranking_hot_to_cold}>
                          <XAxis dataKey="region_id" stroke="#94a3b8" fontSize={9} />
                          <YAxis stroke="#94a3b8" fontSize={9} domain={['auto', 'auto']} width={30} />
                          <Tooltip {...chartTooltipStyle} formatter={(v) => `${fmt(v, 2)} °C`} />
                          <Bar dataKey="LST_curr" name="LST">
                            {s.ranking_hot_to_cold.map((r, i) => <Cell key={i} fill={i === 0 ? '#ef4444' : i === s.ranking_hot_to_cold.length - 1 ? '#3b82f6' : '#64748b'} />)}
                          </Bar>
                        </BarChart>
                      </ResponsiveContainer>
                      {s.signature_vs_city_mean && (
                        <div className="text-[10px] text-slate-400">
                          Hottest vs city: tree {fmt(s.signature_vs_city_mean.tree_cover_pct?.hottest_vs_city, 1, true)} pp,
                          impervious {fmt(s.signature_vs_city_mean.impervious_pct?.hottest_vs_city, 1, true)} pp,
                          NDVI {fmt(s.signature_vs_city_mean.NDVI?.hottest_vs_city, 3, true)}
                        </div>
                      )}
                      {s.history && (
                        <div className="text-[10px] text-slate-400">
                          Across years: {s.history.most_frequent_hottest} hottest in {s.history.hottest_consistency_pct}% of years;
                          {' '}{s.history.most_frequent_coldest} coldest in {s.history.coldest_consistency_pct}%.
                        </div>
                      )}
                    </>
                  )}
                </div>
              ))}
            </div>
          )}
        </Card>

        {trends?.available && <Limits title="Notes" items={trends.notes} />}
      </main>
    </div>
  );
}
