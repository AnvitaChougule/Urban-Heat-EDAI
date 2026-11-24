import React, { useEffect, useState } from 'react';
import Navbar from '../components/Navbar';
import { LineChart, Line, BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Legend, ReferenceDot, Cell } from 'recharts';
import { Target, TrendingDown, IndianRupee, Users, Flame, ClipboardList } from 'lucide-react';
import { v6API } from '../services/api';
import StatCard from '../components/StatCard';
import PlanPlacementMap from '../components/PlanPlacementMap';
import { Card, Loading, ErrorBox, Limits, Pill, Table, deltaColor, fmt, fmtInt, chartTooltipStyle, errMsg } from '../components/V6Common';

const OPTION_COLORS = ['#22c55e', '#f59e0b', '#38bdf8', '#a855f7', '#ef4444', '#14b8a6', '#eab308', '#ec4899'];

export default function OptimalPlan() {
  const [plan, setPlan] = useState(null);
  const [sc, setSc] = useState(null);
  const [err, setErr] = useState(null);

  useEffect(() => {
    v6API.getPlan().then((r) => setPlan(r.data)).catch((e) => setErr(errMsg(e)));
    v6API.getScenarios().then((r) => setSc(r.data)).catch((e) => setErr(errMsg(e)));
  }, []);

  const ch = plan?.chosen;
  const city = plan?.effect_on_hotspots?.find((r) => r.region_id === 'City');

  return (
    <div className="flex flex-col min-h-screen">
      <Navbar title="Optimal Cooling Plan & Intervention Scenarios" />
      <main className="p-6 space-y-6">
        {err && <ErrorBox message={err} />}
        {(!plan || !sc) && !err && <Loading />}

        {plan?.available && (
          <>
            <div className="p-4 rounded-xl bg-slate-900 border border-slate-800 text-xs text-slate-300 leading-relaxed">
              <strong className="text-orange-300">Objective:</strong> {plan.objective_explained}. {plan.method}
              <div className="mt-2 flex flex-wrap gap-2">
                <Pill color="amber">{plan.validation_status}</Pill>
                {plan.costs_are_placeholders && <Pill color="rose">placeholder unit costs</Pill>}
                {Object.entries(plan.costs_per_m2_inr || {}).map(([k, v]) => <Pill key={k}>{k.replace('_', ' ')} ₹{v}/m²</Pill>)}
              </div>
            </div>

            {ch && (
              <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                <StatCard title="Chosen budget" value={fmtInt(ch.budget_crore_inr)} unit="₹ crore" icon={IndianRupee} color="orange"
                  subtitle={`${fmt((ch.budget_fraction || 0) * 100, 1)}% of the blanket cost`} />
                <StatCard title="City ΔLST per resident" value={fmt(ch.city_dLST_C, 2, true)} unit="°C" icon={TrendingDown} color="blue"
                  subtitle={`robust (q10): ${fmt(ch.city_dLST_robust_C, 2, true)} °C`} />
                <StatCard title="Cells treated" value={fmtInt(ch.cells_treated)} icon={Target} color="emerald"
                  subtitle={`spent ₹${fmtInt(ch.spent_crore_inr)} crore`} />
                <StatCard title="People out of hotspots" value={fmtInt(city?.people_removed_from_hotspots)} icon={Users} color="rose"
                  subtitle={city ? `hotspot ${fmtInt(city.hotspot_ha_before)} → ${fmtInt(city.hotspot_ha_after)} ha` : ''} />
              </div>
            )}

            <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
              <Card title="Cost vs cooling curve" icon={TrendingDown} className="xl:col-span-2"
                subtitle="Population-weighted city ΔLST for each budget; the robust curve uses the pessimistic (q10) cooling">
                <ResponsiveContainer width="100%" height={320}>
                  <LineChart data={plan.cost_curve} margin={{ right: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="budget_crore_inr" stroke="#94a3b8" fontSize={10} tickFormatter={(v) => fmtInt(v)} label={{ value: 'Budget (₹ crore)', position: 'insideBottom', offset: -2, fill: '#94a3b8', fontSize: 10 }} />
                    <YAxis stroke="#94a3b8" fontSize={10} unit=" °C" />
                    <Tooltip {...chartTooltipStyle} labelFormatter={(v) => `₹${fmtInt(v)} crore`} formatter={(v) => `${fmt(v, 3, true)} °C`} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Line type="monotone" dataKey="city_dLST_C" name="Median" stroke="#3b82f6" strokeWidth={2} dot={{ r: 3 }} />
                    <Line type="monotone" dataKey="city_dLST_robust_C" name="Robust (q10)" stroke="#f59e0b" strokeDasharray="4 3" dot={false} />
                    {ch && <ReferenceDot x={ch.budget_crore_inr} y={ch.city_dLST_C} r={7} fill="#f97316" stroke="#fff" />}
                  </LineChart>
                </ResponsiveContainer>
              </Card>
              <Card title="What the plan places" icon={ClipboardList} subtitle="Cells per option / pair at the chosen budget">
                <ResponsiveContainer width="100%" height={320}>
                  <BarChart data={plan.option_totals || []} layout="vertical" margin={{ left: 50 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis type="number" stroke="#94a3b8" fontSize={10} />
                    <YAxis type="category" dataKey="option" stroke="#94a3b8" fontSize={9} width={140} />
                    <Tooltip {...chartTooltipStyle} formatter={(v) => fmtInt(v)} />
                    <Bar dataKey="cells" name="Cells">
                      {(plan.option_totals || []).map((o, i) => <Cell key={i} fill={OPTION_COLORS[i % OPTION_COLORS.length]} />)}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </Card>
            </div>

            <PlanPlacementMap />

            <Card title="Plan by region" subtitle="Intervention mix, area, cost and estimated cooling with its 80 % range">
              <Table rows={plan.by_region || []} columns={[
                { key: 'label', label: 'Region' },
                { key: 'mix', label: 'Interventions (cells)', render: (r) => (
                  <div className="flex flex-wrap gap-1">{r.mix.map((m) => <Pill key={m.option}>{m.option}: {fmtInt(m.cells)}</Pill>)}</div>
                ) },
                { key: 'area_treated_ha', label: 'Area (ha)', align: 'right', render: (r) => fmt(r.area_treated_ha, 0) },
                { key: 'cost_crore_inr', label: '₹ crore', align: 'right', render: (r) => fmt(r.cost_crore_inr, 0) },
                { key: 'pop_weighted_dLST_C', label: 'ΔLST / resident', align: 'right', render: (r) => (
                  <span style={{ color: deltaColor(r.pop_weighted_dLST_C) }}>{fmt(r.pop_weighted_dLST_C, 2, true)} °C</span>
                ) },
                { key: 'range80_C', label: '80% range', align: 'right', render: (r) => `${fmt(r.range80_C?.[0], 2)} to ${fmt(r.range80_C?.[1], 2)}` },
                { key: 'people_cooled_ge_threshold', label: 'People ≥0.5 °C', align: 'right', render: (r) => fmtInt(r.people_cooled_ge_threshold) }
              ]} />
            </Card>

            {plan.effect_on_hotspots && (
              <Card title="Effect on persistent hotspots" icon={Flame} subtitle={plan.effect_on_hotspots_note}>
                <ResponsiveContainer width="100%" height={260}>
                  <BarChart data={plan.effect_on_hotspots.filter((r) => r.region_id !== 'City')}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="region_id" stroke="#94a3b8" fontSize={11} />
                    <YAxis stroke="#94a3b8" fontSize={10} />
                    <Tooltip {...chartTooltipStyle} formatter={(v) => fmtInt(v)} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar dataKey="people_before" name="People in hotspots — before" fill="#dc2626" />
                    <Bar dataKey="people_after" name="after the plan" fill="#3b82f6" />
                  </BarChart>
                </ResponsiveContainer>
              </Card>
            )}
          </>
        )}

        {sc?.available && (
          <Card title="Blanket scenarios — each option on every suitable cell" icon={Target}
            subtitle={`${sc.season}, ${sc.dates.length} dates. ${sc.validation_status}.`}>
            <Table rows={sc.blanket_scenarios} columns={[
              { key: 'scenario', label: 'Option' },
              { key: 'cells_treated', label: 'Cells', align: 'right', render: (r) => fmtInt(r.cells_treated) },
              { key: 'area_treated_ha', label: 'Area (ha)', align: 'right', render: (r) => fmtInt(r.area_treated_ha) },
              { key: 'dLST_treated_cells_C', label: 'ΔLST treated', align: 'right', render: (r) => (
                <span style={{ color: deltaColor(r.dLST_treated_cells_C) }}>{fmt(r.dLST_treated_cells_C, 2, true)} °C</span>
              ) },
              { key: 'range80_treated_C', label: '80% range', align: 'right' },
              { key: 'dLST_hottest20pct_cells_C', label: 'Hottest 20%', align: 'right', render: (r) => fmt(r.dLST_hottest20pct_cells_C, 2, true) },
              { key: 'city_pop_weighted_dLST_C', label: 'Per resident', align: 'right', render: (r) => fmt(r.city_pop_weighted_dLST_C, 2, true) },
              { key: 'people_cooled_ge_threshold', label: 'People ≥0.5 °C', align: 'right', render: (r) => fmtInt(r.people_cooled_ge_threshold) },
              { key: 'extrapolated_cells_%', label: 'Extrapolated', align: 'right', render: (r) => `${fmt(r['extrapolated_cells_%'], 1)}%` },
              { key: 'usable_for_advice', label: 'Use', render: (r) => r.usable_for_advice ? <Pill color="emerald">yes</Pill> : <Pill color="rose">excluded</Pill> }
            ]} />
            {sc.index_checks?.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2 text-[10px]">
                {sc.index_checks.map((c, i) => (
                  <Pill key={i} color={c.ok ? 'emerald' : 'rose'}>{c.relation} = {c.value} ({c.expected}) {c.ok ? '✓' : '✗'}</Pill>
                ))}
              </div>
            )}
            <div className="mt-4"><Limits items={[...(sc.limits || []), ...(plan?.limits || [])]} /></div>
          </Card>
        )}
      </main>
    </div>
  );
}
