import React, { useEffect, useState } from 'react';
import Navbar from '../components/Navbar';
import { MapContainer, TileLayer, CircleMarker, Popup } from 'react-leaflet';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Legend } from 'recharts';
import { Flame, Users, Map as MapIcon, Layers } from 'lucide-react';
import { v6API } from '../services/api';
import StatCard from '../components/StatCard';
import HeatIndexPanel from '../components/HeatIndexPanel';
import { Card, Loading, ErrorBox, Limits, Table, SEASONS, fmt, fmtInt, chartTooltipStyle, errMsg } from '../components/V6Common';

const CLASS_COLORS = {
  'persistent hotspot': '#dc2626',
  'frequent hotspot': '#f97316',
  'frequent coldspot': '#60a5fa',
  'persistent coldspot': '#1d4ed8'
};

export default function HeatStressHotspots() {
  const [season, setSeason] = useState('Pre-Monsoon');
  const [hs, setHs] = useState(null);
  const [cells, setCells] = useState(null);
  const [err, setErr] = useState(null);
  const [showCold, setShowCold] = useState(true);

  useEffect(() => {
    setHs(null); setCells(null); setErr(null);
    v6API.getHeatStress(season).then((r) => setHs(r.data)).catch((e) => setErr(errMsg(e)));
    v6API.getHotspotCells(season, 15000).then((r) => setCells(r.data)).catch(() => setCells({ available: false }));
  }, [season]);

  const seasonRow = hs?.by_season?.find((r) => r.season === season);
  const pts = (cells?.points || []).filter((p) => showCold || p.cls.includes('hotspot'));

  return (
    <div className="flex flex-col min-h-screen">
      <Navbar title="Heat Stress, Hotspots & Exposure" />
      <main className="p-6 space-y-6">
        <div className="flex flex-wrap items-center gap-3">
          <span className="text-xs text-slate-400">Season</span>
          {SEASONS.map((s) => (
            <button key={s} onClick={() => setSeason(s)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium border ${season === s ? 'bg-orange-500/15 text-orange-300 border-orange-500/40' : 'border-slate-700 text-slate-400 hover:text-slate-200'}`}>
              {s}
            </button>
          ))}
        </div>

        {err && <ErrorBox message={err} />}
        {!hs && !err && <Loading />}
        {hs && hs.available === false && <ErrorBox message={hs.error} />}

        {hs?.available && (
          <>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <StatCard title="Persistent hotspot area" value={fmtInt(seasonRow?.persistent_hotspot_ha)} unit="ha" icon={Flame} color="rose"
                subtitle={seasonRow?.note || `FDR-controlled: ${fmtInt(seasonRow?.persistent_hotspot_ha_FDR)} ha`} />
              <StatCard title="People in hotspots" value={fmtInt(seasonRow?.people)} icon={Users} color="orange"
                subtitle={`${fmt(seasonRow?.['share_of_city_people_%'], 1)}% of city residents`} />
              <StatCard title="Persistent coldspots" value={fmtInt(seasonRow?.persistent_coldspot_ha)} unit="ha" icon={Layers} color="blue"
                subtitle="cool islands to protect" />
              <StatCard title="Classified cells" value={fmtInt(seasonRow?.classified_cells)} icon={MapIcon} color="emerald"
                subtitle={hs.variant} />
            </div>

            <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
              <Card title="Hotspot map (Getis-Ord Gi*)" icon={MapIcon} className="xl:col-span-2"
                subtitle={cells?.available ? `${fmtInt(pts.length)} classified urban cells shown` : 'Cell map not available'}
                right={<label className="text-[11px] text-slate-400 flex items-center gap-1.5"><input type="checkbox" checked={showCold} onChange={(e) => setShowCold(e.target.checked)} className="accent-blue-500" />coldspots</label>}>
                <div className="relative h-[480px] rounded-lg overflow-hidden border border-slate-800">
                  {!cells ? <Loading /> : (
                    <MapContainer center={[18.5204, 73.8567]} zoom={11} scrollWheelZoom preferCanvas className="w-full h-full">
                      <TileLayer attribution='&copy; CARTO' url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png" />
                      {pts.map((p, i) => (
                        <CircleMarker key={i} center={[p.lat, p.lon]} radius={2.5}
                          pathOptions={{ fillColor: CLASS_COLORS[p.cls] || '#94a3b8', fillOpacity: 0.8, weight: 0 }}>
                          <Popup>
                            <div className="text-xs space-y-1">
                              <div className="font-bold" style={{ color: CLASS_COLORS[p.cls] }}>{p.cls}</div>
                              <div>R{p.region} · {p.lcz}</div>
                              <div>Hot on {fmt((p.hot_share || 0) * 100, 0)}% of dates</div>
                              <div>Residents: {fmtInt(p.population)}</div>
                            </div>
                          </Popup>
                        </CircleMarker>
                      ))}
                    </MapContainer>
                  )}
                  <div className="absolute bottom-3 right-3 z-[400] bg-slate-950/90 border border-slate-700 rounded-lg p-2 text-[10px] text-slate-300 space-y-0.5">
                    {Object.entries(CLASS_COLORS).map(([k, c]) => (
                      <div key={k} className="flex items-center gap-1.5"><span className="w-3 h-3 rounded-sm" style={{ background: c }} />{k}</div>
                    ))}
                  </div>
                </div>
              </Card>

              <Card title="People in hotspots by region" icon={Users} subtitle={`${season}, ranked`}>
                <ResponsiveContainer width="100%" height={460}>
                  <BarChart data={hs.regions} layout="vertical" margin={{ left: 10 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis type="number" stroke="#94a3b8" fontSize={10} />
                    <YAxis type="category" dataKey="region_id" stroke="#94a3b8" fontSize={11} width={30} />
                    <Tooltip {...chartTooltipStyle} formatter={(v) => fmtInt(v)} />
                    <Bar dataKey="people_in_hotspots" name="People in hotspots" fill="#f97316" />
                  </BarChart>
                </ResponsiveContainer>
              </Card>
            </div>

            <Card title="Exposure by region" subtitle={hs.method}>
              <Table rows={hs.regions} columns={[
                { key: 'label', label: 'Region' },
                { key: 'cells', label: 'Cells', align: 'right', render: (r) => fmtInt(r.cells) },
                { key: 'persistent_hotspot_ha', label: 'Hotspot (ha)', align: 'right', render: (r) => fmtInt(r.persistent_hotspot_ha) },
                { key: 'hotspot_share_of_area_%', label: 'Share of area', align: 'right', render: (r) => `${fmt(r['hotspot_share_of_area_%'], 1)}%` },
                { key: 'people_in_hotspots', label: 'People in hotspots', align: 'right', render: (r) => fmtInt(r.people_in_hotspots) },
                { key: 'share_of_region_people_%', label: 'Share of residents', align: 'right', render: (r) => `${fmt(r['share_of_region_people_%'], 1)}%` }
              ]} />
            </Card>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <Card title="Most exposed local climate zones" subtitle={`${season}, urban LCZs`}>
                <Table dense rows={hs.lcz.slice(0, 10)} columns={[
                  { key: 'name', label: 'LCZ' },
                  { key: 'cells', label: 'Cells', align: 'right', render: (r) => fmtInt(r.cells) },
                  { key: 'hotspot_share_%', label: 'Hot share', align: 'right', render: (r) => `${fmt(r['hotspot_share_%'], 1)}%` },
                  { key: 'people_in_hotspots', label: 'People', align: 'right', render: (r) => fmtInt(r.people_in_hotspots) }
                ]} />
              </Card>
              <Card title="Largest hotspot clusters" subtitle="Pre-Monsoon connected hotspot clusters, ranked by residents">
                <Table dense rows={hs.clusters} columns={[
                  { key: 'cluster', label: '#' },
                  { key: 'regions', label: 'Regions' },
                  { key: 'area_ha', label: 'Area (ha)', align: 'right', render: (r) => fmtInt(r.area_ha) },
                  { key: 'people', label: 'People', align: 'right', render: (r) => fmtInt(r.people) },
                  { key: 'LST_above_city_mean_C', label: 'vs city', align: 'right', render: (r) => `${fmt(r.LST_above_city_mean_C, 2, true)} °C` },
                  { key: 'vs_city_mean', label: 'Surface vs city mean' }
                ]} />
              </Card>
            </div>

            <Card title="All seasons" subtitle="Urban cells (LCZ 1-8, 10) and city-wide">
              <ResponsiveContainer width="100%" height={240}>
                <BarChart data={hs.by_season.map((r) => ({ ...r, citywide: hs.citywide_including_non_urban.find((c) => c.season === r.season)?.persistent_hotspot_ha }))}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="season" stroke="#94a3b8" fontSize={11} />
                  <YAxis stroke="#94a3b8" fontSize={11} />
                  <Tooltip {...chartTooltipStyle} formatter={(v) => fmtInt(v)} />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Bar dataKey="persistent_hotspot_ha" name="Hotspot ha (urban)" fill="#dc2626" />
                  <Bar dataKey="citywide" name="Hotspot ha (city-wide)" fill="#fb923c" />
                  <Bar dataKey="persistent_coldspot_ha" name="Coldspot ha (urban)" fill="#3b82f6" />
                </BarChart>
              </ResponsiveContainer>
            </Card>

            <HeatIndexPanel />

            <Limits items={hs.limits.filter((t) => !t.startsWith('UTCI / heat index'))} />
          </>
        )}
      </main>
    </div>
  );
}
