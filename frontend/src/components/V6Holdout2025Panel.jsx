import React, { useEffect, useState } from 'react';
import { MapContainer, TileLayer, CircleMarker, Popup } from 'react-leaflet';
import { ShieldCheck, Map as MapIcon } from 'lucide-react';
import { v6API } from '../services/api';
import { Card, Loading, ErrorBox, Pill, Table, fmt, fmtInt, errMsg } from './V6Common';

// prediction error colour: blue = model too cool, red = model too warm
function errColor(e) {
  if (e == null) return '#64748b';
  if (e <= -2) return '#1d4ed8';
  if (e <= -1) return '#60a5fa';
  if (e < -0.25) return '#bfdbfe';
  if (e <= 0.25) return '#e2e8f0';
  if (e < 1) return '#fecaca';
  if (e < 2) return '#f87171';
  return '#b91c1c';
}

/** 2025 out-of-sample results of the v6 model (cv_predictions.parquet): headline stats, seasons, error map. */
export default function V6Holdout2025Panel({ showMap = true }) {
  const [h, setH] = useState(null);
  const [mp, setMp] = useState(null);
  const [err, setErr] = useState(null);

  useEffect(() => {
    v6API.getHoldout2025().then((r) => setH(r.data)).catch((e) => setErr(errMsg(e)));
    if (showMap) v6API.getHoldout2025Map(12000).then((r) => setMp(r.data)).catch(() => setMp({ available: false }));
  }, [showMap]);

  if (err) return <ErrorBox message={`v6 2025 results: ${err}`} />;
  if (!h) return <Card><Loading label="Loading v6 2025 out-of-sample results…" /></Card>;
  if (!h.available) return <ErrorBox message={h.error || 'v6 2025 results unavailable'} />;

  const stat = (label, pred, meas, color) => (
    <div className="p-3.5 rounded-xl bg-slate-950/70 border border-slate-800">
      <span className="text-[10px] text-slate-400 uppercase">{label}</span>
      <p className={`text-lg font-bold font-mono mt-1 ${color}`}>{fmt(pred, 2)}°C</p>
      <p className="text-[10px] text-slate-400 font-mono">measured {fmt(meas, 2)}°C</p>
    </div>
  );

  return (
    <Card title="2025 land-surface temperature — v6 physics-informed model (out-of-sample)" icon={ShieldCheck}
      subtitle={h.method}
      right={<Pill color="emerald">R² {fmt(h.metrics.R2, 3)} · MAE {fmt(h.metrics.MAE, 2)}°C</Pill>}>
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        {stat('Mean LST', h.predicted.mean, h.measured.mean, 'text-white')}
        {stat('Median LST', h.predicted.P50, h.measured.P50, 'text-white')}
        {stat('10th Percentile (P10)', h.predicted.P10, h.measured.P10, 'text-emerald-400')}
        {stat('90th Percentile (P90)', h.predicted.P90, h.measured.P90, 'text-rose-400')}
        <div className="p-3.5 rounded-xl bg-slate-950/70 border border-slate-800">
          <span className="text-[10px] text-slate-400 uppercase">RMSE / bias</span>
          <p className="text-lg font-bold font-mono text-slate-200 mt-1">{fmt(h.metrics.RMSE, 2)}°C</p>
          <p className="text-[10px] text-slate-400 font-mono">bias {fmt(h.metrics.bias, 2, true)}°C</p>
        </div>
        <div className="p-3.5 rounded-xl bg-slate-950/70 border border-slate-800">
          <span className="text-[10px] text-slate-400 uppercase">Coverage</span>
          <p className="text-lg font-bold font-mono text-slate-200 mt-1">{fmtInt(h.n_rows)}</p>
          <p className="text-[10px] text-slate-400">cell × date rows · {fmtInt(h.n_cells)} cells · {h.n_dates} dates</p>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6 mt-5">
        <div>
          <h4 className="text-xs font-semibold text-white mb-2">By season (predicted vs measured)</h4>
          <Table dense rows={h.by_season} columns={[
            { key: 'season', label: 'Season' },
            { key: 'dates', label: 'Dates', align: 'right' },
            { key: 'pm', label: 'Mean', align: 'right', render: (r) => `${fmt(r.predicted.mean, 1)} / ${fmt(r.measured.mean, 1)}` },
            { key: 'p90', label: 'P90', align: 'right', render: (r) => `${fmt(r.predicted.P90, 1)} / ${fmt(r.measured.P90, 1)}` },
            { key: 'mae', label: 'MAE', align: 'right', render: (r) => fmt(r.metrics.MAE, 2) },
            { key: 'bias', label: 'Bias', align: 'right', render: (r) => fmt(r.metrics.bias, 2, true) }
          ]} />
          <h4 className="text-xs font-semibold text-white mt-4 mb-2">By region</h4>
          <Table dense rows={h.by_region} columns={[
            { key: 'label', label: 'Region' },
            { key: 'm24', label: '2024 meas.', align: 'right', render: (r) => fmt(r.measured_2024_C, 2) },
            { key: 'm25', label: '2025 meas.', align: 'right', render: (r) => fmt(r.measured_2025_C, 2) },
            { key: 'p25', label: '2025 v6', align: 'right', render: (r) => fmt(r.predicted_2025_C, 2) },
            { key: 'p90', label: 'P90 v6 / meas.', align: 'right', render: (r) => `${fmt(r.predicted_p90_C, 1)} / ${fmt(r.measured_p90_C, 1)}` },
            { key: 'MAE', label: 'MAE', align: 'right', render: (r) => fmt(r.MAE, 2) }
          ]} />
          {h.strict_spatio_temporal && (
            <p className="text-[10px] text-slate-400 mt-2">
              Strict test (also unseen 2 km blocks): R² {fmt(h.strict_spatio_temporal.metrics.R2, 3)}, MAE {fmt(h.strict_spatio_temporal.metrics.MAE, 2)}°C,
              P90 {fmt(h.strict_spatio_temporal.predicted.P90, 1)}°C. 80 % range covers {fmt((h.interval80_coverage || 0) * 100, 1)}% of measurements (conservative).
            </p>
          )}
        </div>

        {showMap && (
          <div>
            <h4 className="text-xs font-semibold text-white mb-2 flex items-center gap-1.5"><MapIcon className="w-3.5 h-3.5 text-orange-400" />Prediction error per cell (2025 mean, v6 − measured)</h4>
            <div className="relative h-[380px] rounded-lg overflow-hidden border border-slate-800">
              {!mp ? <Loading /> : !mp.available ? <p className="p-4 text-xs text-slate-400">Map unavailable.</p> : (
                <MapContainer center={[18.5204, 73.8567]} zoom={10} scrollWheelZoom preferCanvas className="w-full h-full">
                  <TileLayer attribution='&copy; CARTO' url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png" />
                  {mp.points.map((p, i) => (
                    <CircleMarker key={i} center={[p.lat, p.lon]} radius={2.2} pathOptions={{ fillColor: errColor(p.err), fillOpacity: 0.85, weight: 0 }}>
                      <Popup>
                        <div className="text-xs space-y-0.5">
                          <div className="font-bold">R{p.region} · error {fmt(p.err, 2, true)}°C</div>
                          <div>v6 {fmt(p.pred, 1)}°C · measured {fmt(p.obs, 1)}°C ({p.dates} dates)</div>
                        </div>
                      </Popup>
                    </CircleMarker>
                  ))}
                </MapContainer>
              )}
              <div className="absolute bottom-2 right-2 z-[400] bg-slate-950/90 border border-slate-700 rounded p-1.5 text-[9px] text-slate-300 space-y-0.5">
                {[['≤ −2 (too cool)', -2], ['−1', -1], ['±0.25', 0], ['+1', 1.5], ['≥ +2 (too warm)', 2]].map(([l, v]) => (
                  <div key={l} className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-sm" style={{ background: errColor(v) }} />{l}</div>
                ))}
              </div>
            </div>
            {mp?.error_percentiles && (
              <p className="text-[10px] text-slate-400 mt-1">Cell errors: P10 {fmt(mp.error_percentiles.P10, 2)} · median {fmt(mp.error_percentiles.P50, 2)} · P90 {fmt(mp.error_percentiles.P90, 2)}°C</p>
            )}
          </div>
        )}
      </div>
    </Card>
  );
}
