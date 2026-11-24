import React, { useEffect, useRef, useState } from 'react';
import Navbar from '../components/Navbar';
import { v6API } from '../services/api';
import {
  FileText, Download, Printer, FileCode, FileArchive, Image as ImageIcon, RefreshCw, ListOrdered, Sparkles, Newspaper, CheckCircle2, Circle
} from 'lucide-react';
import { ErrorBox, Loading, errMsg } from '../components/V6Common';

const SEASONS = ['Pre-Monsoon', 'Post-Monsoon', 'Winter', 'All'];
const KINDS = [
  ['predicted', 'Predicted'], ['observed', 'Measured'], ['error', 'Error'], ['comparison', '3-panel']
];

function ExportButton({ href, icon: Icon, label, sub, primary, onClick, download = true }) {
  const cls = `flex items-center gap-3 w-full px-3.5 py-3 rounded-lg border text-left transition ${
    primary ? 'bg-orange-500 hover:bg-orange-600 border-orange-500 text-white' : 'bg-slate-900 hover:bg-slate-800 border-slate-700 text-slate-200'}`;
  const body = (
    <>
      <Icon className={`w-5 h-5 shrink-0 ${primary ? 'text-white' : 'text-orange-400'}`} />
      <span className="min-w-0">
        <span className="block text-xs font-semibold">{label}</span>
        {sub && <span className={`block text-[10px] ${primary ? 'text-orange-100' : 'text-slate-400'}`}>{sub}</span>}
      </span>
    </>
  );
  return onClick
    ? <button onClick={onClick} className={cls}>{body}</button>
    : <a href={href} download={download || undefined} className={cls}>{body}</a>;
}

export default function Reports() {
  const [rep, setRep] = useState(null);
  const [err, setErr] = useState(null);
  const [frameKey, setFrameKey] = useState(0);
  const [frameLoaded, setFrameLoaded] = useState(false);
  const [frameH, setFrameH] = useState(1400);
  const [mapSeason, setMapSeason] = useState('Pre-Monsoon');
  const frameRef = useRef(null);

  const load = () => {
    setErr(null); setRep(null); setFrameLoaded(false);
    v6API.getReport().then((r) => setRep(r.data)).catch((e) => setErr(errMsg(e)));
    setFrameKey((k) => k + 1);
  };
  useEffect(load, []);

  const printReport = () => {
    const w = frameRef.current?.contentWindow;
    if (w) { w.focus(); w.print(); }
  };

  return (
    <div className="flex-1 flex flex-col min-h-screen bg-slate-900">
      <Navbar title="Reports & Export" />

      <main className="p-6 space-y-5 max-w-7xl mx-auto w-full">
        {/* Header */}
        <div className="p-5 rounded-xl bg-slate-950/80 border border-slate-800 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-lg bg-orange-500/20 text-orange-400"><FileText className="w-6 h-6" /></div>
            <div>
              <h3 className="text-base font-bold text-white">Pune Urban Heat Assessment 2025</h3>
              <p className="text-xs text-slate-400">
                Land-surface temperature, hotspots, drivers, cooling options and the optimised plan — EDAI v6 model
                {rep?.generated && <> · generated {rep.generated}</>}
              </p>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <button onClick={printReport} disabled={!frameLoaded}
              className="px-4 py-2 rounded-lg bg-orange-500 hover:bg-orange-600 disabled:opacity-50 text-white text-xs font-semibold flex items-center gap-1.5">
              <Printer className="w-4 h-4" /> Print / Save as PDF
            </button>
            <button onClick={load} className="px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium flex items-center gap-1.5">
              <RefreshCw className="w-4 h-4" /> Regenerate
            </button>
          </div>
        </div>

        {err && <ErrorBox message={`Report unavailable: ${err}`} />}

        {/* Headline cards */}
        {rep?.cards?.length > 0 && (
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-3">
            {rep.cards.map((c) => (
              <div key={c.label} className="p-4 rounded-xl bg-slate-950/70 border border-slate-800">
                <div className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold">{c.label}</div>
                <div className="text-xl font-bold text-white font-mono mt-1">{c.value}</div>
                <div className="text-[11px] text-slate-400 mt-0.5">{c.sub}</div>
              </div>
            ))}
          </div>
        )}

        <div className="grid grid-cols-1 xl:grid-cols-[1fr_300px] gap-5 items-start">
          {/* Document view: exactly the HTML that is downloaded / printed */}
          <div className="rounded-xl border border-slate-800 bg-slate-200 overflow-hidden">
            {!frameLoaded && <div className="bg-slate-950"><Loading label="Building the report (maps, tables, analysis)…" /></div>}
            <iframe key={frameKey} ref={frameRef} title="Pune heat report" src={v6API.reportHtmlUrl()}
              onLoad={(e) => {
                setFrameLoaded(true);
                try { setFrameH(e.target.contentDocument.documentElement.scrollHeight + 20); } catch { /* keep default */ }
              }}
              className={`w-full bg-white ${frameLoaded ? '' : 'h-0'}`} style={{ height: frameLoaded ? `${frameH}px` : 0, border: 0 }} />
          </div>

          {/* Export centre */}
          <aside className="order-first xl:order-none grid grid-cols-1 md:grid-cols-2 xl:grid-cols-1 gap-4 xl:sticky xl:top-20">
            <div className="p-4 rounded-xl bg-slate-950/80 border border-slate-800 space-y-2">
              <h4 className="text-xs font-semibold text-white uppercase tracking-wider mb-1">Report</h4>
              <ExportButton primary icon={Printer} label="Save as PDF" sub="Opens the print dialog — choose “Save as PDF”" onClick={printReport} />
              <ExportButton href={v6API.reportHtmlUrl(true)} icon={FileCode} label="HTML report" sub="Single file, maps embedded, opens in any browser" />
              <ExportButton href={v6API.reportMdUrl()} icon={FileText} label="Markdown report" sub="For GitHub, wikis, editing" />
            </div>

            <div className="p-4 rounded-xl bg-slate-950/80 border border-slate-800 space-y-2">
              <h4 className="text-xs font-semibold text-white uppercase tracking-wider mb-1">Data</h4>
              <ExportButton href={v6API.tablesZipUrl()} icon={FileArchive} label="All tables (CSV, ZIP)"
                sub="21 files: regions, seasons, hotspots, drivers, trends, scenarios, plan, and every 100 m cell" />
            </div>

            <div className="p-4 rounded-xl bg-slate-950/80 border border-slate-800">
              <h4 className="text-xs font-semibold text-white uppercase tracking-wider mb-2 flex items-center gap-1.5"><ImageIcon className="w-3.5 h-3.5" />Heat maps (PNG)</h4>
              <select value={mapSeason} onChange={(e) => setMapSeason(e.target.value)}
                className="w-full mb-2 bg-slate-900 border border-slate-700 rounded px-2 py-1.5 text-xs text-white">
                {SEASONS.map((s) => <option key={s} value={s}>{s === 'All' ? 'All 2025 dates' : s}</option>)}
              </select>
              <div className="grid grid-cols-2 gap-2">
                {KINDS.map(([k, l]) => (
                  <a key={k} href={v6API.heatmapImageUrl(mapSeason, k)} download={`pune_2025_${mapSeason.replace('-', '').toLowerCase()}_${k}.png`}
                    className="flex items-center justify-center gap-1.5 px-2 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700 text-[11px] text-slate-200">
                    <Download className="w-3.5 h-3.5 text-orange-400" />{l}
                  </a>
                ))}
              </div>
            </div>

            {rep && (
              <div className="p-4 rounded-xl bg-slate-950/80 border border-slate-800">
                <h4 className="text-xs font-semibold text-white uppercase tracking-wider mb-2 flex items-center gap-1.5"><ListOrdered className="w-3.5 h-3.5" />Contents</h4>
                <ol className="space-y-1 text-[11px] text-slate-300">
                  {rep.sections.map((s) => <li key={s}>{s}</li>)}
                </ol>
                <div className="mt-3 pt-3 border-t border-slate-800 space-y-1 text-[11px]">
                  <div className={`flex items-center gap-1.5 ${rep.has_ai ? 'text-emerald-300' : 'text-slate-500'}`}>
                    {rep.has_ai ? <CheckCircle2 className="w-3.5 h-3.5" /> : <Circle className="w-3.5 h-3.5" />}
                    <Sparkles className="w-3 h-3" /> AI analysis {rep.has_ai ? 'included' : '— open Cooling Strategies first'}
                  </div>
                  <div className={`flex items-center gap-1.5 ${rep.has_news ? 'text-emerald-300' : 'text-slate-500'}`}>
                    {rep.has_news ? <CheckCircle2 className="w-3.5 h-3.5" /> : <Circle className="w-3.5 h-3.5" />}
                    <Newspaper className="w-3 h-3" /> News {rep.has_news ? 'included' : 'not available'}
                  </div>
                </div>
              </div>
            )}
          </aside>
        </div>
      </main>
    </div>
  );
}
