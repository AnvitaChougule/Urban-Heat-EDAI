import React, { useEffect, useMemo, useState } from 'react';
import Navbar from '../components/Navbar';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Cell, ReferenceLine, ErrorBar, Legend } from 'recharts';
import { Activity, Layers } from 'lucide-react';
import { v6API } from '../services/api';
import { Card, Loading, ErrorBox, Limits, Table, GROUP_COLORS, fmt, chartTooltipStyle, errMsg } from '../components/V6Common';

function GroupBars({ groups, height = 280 }) {
  const data = groups.map((g) => ({
    ...g, err: [Math.max((g.mean_C ?? 0) - (g.lo90_C ?? g.mean_C ?? 0), 0), Math.max((g.hi90_C ?? g.mean_C ?? 0) - (g.mean_C ?? 0), 0)]
  }));
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} layout="vertical" margin={{ left: 40, right: 20 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
        <XAxis type="number" stroke="#94a3b8" fontSize={10} unit=" °C" />
        <YAxis type="category" dataKey="group" stroke="#94a3b8" fontSize={10} width={130} />
        <ReferenceLine x={0} stroke="#64748b" />
        <Tooltip {...chartTooltipStyle} formatter={(v, n, p) => [`${fmt(v, 2, true)} °C (90%: ${fmt(p.payload.lo90_C, 2)} to ${fmt(p.payload.hi90_C, 2)})`, 'Contribution']} />
        <Bar dataKey="mean_C">
          {data.map((g, i) => <Cell key={i} fill={GROUP_COLORS[g.group] || '#94a3b8'} />)}
          <ErrorBar dataKey="err" width={4} stroke="#e2e8f0" direction="x" />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

export default function HeatDrivers() {
  const [dc, setDc] = useState(null);
  const [err, setErr] = useState(null);
  const [region, setRegion] = useState('R1');
  const [season, setSeason] = useState('All seasons');

  useEffect(() => {
    v6API.getDrivers().then((r) => setDc(r.data)).catch((e) => setErr(errMsg(e)));
  }, []);

  const regionRec = useMemo(() => {
    if (!dc?.available) return null;
    if (season === 'All seasons') return dc.by_region.find((r) => r.region_id === region);
    return dc.by_region_season.find((r) => r.region_id === region && r.season === season);
  }, [dc, region, season]);

  const groupNames = useMemo(() => (dc?.city_ranking || []).map((g) => g.group), [dc]);
  const stacked = useMemo(() => (dc?.by_region || []).map((r) => {
    const o = { region_id: r.region_id };
    r.groups.forEach((g) => { o[g.group] = g.mean_C; });
    o.total = r.total_vs_reference_model_C;
    return o;
  }), [dc]);
  const seasonsAvail = useMemo(() => ['All seasons', ...new Set((dc?.by_region_season || []).map((r) => r.season))], [dc]);

  return (
    <div className="flex flex-col min-h-screen">
      <Navbar title="Heat Drivers — grouped °C contributions vs green reference" />
      <main className="p-6 space-y-6">
        {err && <ErrorBox message={err} />}
        {!dc && !err && <Loading />}
        {dc && dc.available === false && <ErrorBox message={dc.error} />}
        {dc?.available && (
          <>
            <div className="p-4 rounded-xl bg-slate-900 border border-slate-800 text-xs text-slate-300 leading-relaxed">
              <strong className="text-orange-300">Reference:</strong> {dc.reference}. {dc.reading_guide}
              <div className="text-slate-400 mt-1">{dc.method}</div>
            </div>

            <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
              <Card title="City-wide driver ranking" icon={Activity} subtitle="Mean contribution across regions (°C vs tree-covered cells)">
                <ResponsiveContainer width="100%" height={300}>
                  <BarChart data={dc.city_ranking} layout="vertical" margin={{ left: 40, right: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis type="number" stroke="#94a3b8" fontSize={10} unit=" °C" />
                    <YAxis type="category" dataKey="group" stroke="#94a3b8" fontSize={10} width={130} />
                    <ReferenceLine x={0} stroke="#64748b" />
                    <Tooltip {...chartTooltipStyle} formatter={(v) => `${fmt(v, 2, true)} °C`} />
                    <Bar dataKey="mean_C" name="Contribution">
                      {dc.city_ranking.map((g, i) => <Cell key={i} fill={GROUP_COLORS[g.group] || '#94a3b8'} />)}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </Card>

              <Card title="Region detail" icon={Layers}
                subtitle={regionRec ? `Model total ${fmt(regionRec.total_vs_reference_model_C, 2, true)} °C · observed ${fmt(regionRec.observed_vs_reference_C, 2, true)} °C vs reference` : ''}
                right={
                  <div className="flex gap-2">
                    <select value={region} onChange={(e) => setRegion(e.target.value)} className="bg-slate-950 border border-slate-700 rounded px-2 py-1 text-xs text-white">
                      {dc.by_region.map((r) => <option key={r.region_id} value={r.region_id}>{r.region_id}</option>)}
                    </select>
                    <select value={season} onChange={(e) => setSeason(e.target.value)} className="bg-slate-950 border border-slate-700 rounded px-2 py-1 text-xs text-white">
                      {seasonsAvail.map((s) => <option key={s}>{s}</option>)}
                    </select>
                  </div>
                }>
                {regionRec ? <GroupBars groups={regionRec.groups} /> : <p className="text-xs text-slate-400">No data for this combination.</p>}
                {regionRec && (
                  <p className="text-[11px] text-slate-400 mt-2">
                    Largest warming: <span className="text-rose-300">{regionRec.largest_warming_group || '—'}</span> ·
                    largest cooling: <span className="text-sky-300">{regionRec.largest_cooling_group || '—'}</span>
                  </p>
                )}
              </Card>
            </div>

            <Card title="Contributions by region" subtitle="Stacked driver groups (°C); positive = warmer than the green reference">
              <ResponsiveContainer width="100%" height={320}>
                <BarChart data={stacked} stackOffset="sign">
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="region_id" stroke="#94a3b8" fontSize={11} />
                  <YAxis stroke="#94a3b8" fontSize={11} unit=" °C" />
                  <ReferenceLine y={0} stroke="#64748b" />
                  <Tooltip {...chartTooltipStyle} formatter={(v) => `${fmt(v, 2, true)} °C`} />
                  <Legend wrapperStyle={{ fontSize: 10 }} />
                  {groupNames.map((g) => <Bar key={g} dataKey={g} stackId="a" fill={GROUP_COLORS[g] || '#94a3b8'} />)}
                </BarChart>
              </ResponsiveContainer>
            </Card>

            <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
              <Card title="By season" subtitle="City-wide contribution per season">
                <Table dense rows={dc.by_season} columns={[
                  { key: 'season', label: 'Season' },
                  ...groupNames.slice(0, 5).map((g) => ({
                    key: g, label: g, align: 'right',
                    render: (r) => fmt(r.groups.find((x) => x.group === g)?.mean_C, 2, true)
                  })),
                  { key: 'total', label: 'Total (model)', align: 'right', render: (r) => fmt(r.total_vs_reference_model_C, 2, true) }
                ]} />
              </Card>
              <Card title="Grouped permutation importance (spatial CV)" subtitle="Increase in RMSE when a driver group is shuffled — a second opinion that handles correlated features">
                <ResponsiveContainer width="100%" height={240}>
                  <BarChart data={dc.permutation_importance_spatial_cv} layout="vertical" margin={{ left: 40 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis type="number" stroke="#94a3b8" fontSize={10} unit=" °C" />
                    <YAxis type="category" dataKey="group" stroke="#94a3b8" fontSize={10} width={130} />
                    <Tooltip {...chartTooltipStyle} formatter={(v) => `${fmt(v, 2)} °C`} />
                    <Bar dataKey="rmse_increase_C" name="RMSE increase">
                      {dc.permutation_importance_spatial_cv.map((g, i) => <Cell key={i} fill={GROUP_COLORS[g.group] || '#94a3b8'} />)}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </Card>
            </div>

            <Limits items={dc.limits} />
          </>
        )}
      </main>
    </div>
  );
}
