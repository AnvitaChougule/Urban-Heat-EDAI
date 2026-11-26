import React, { useState, useEffect } from 'react';
import Navbar from '../components/Navbar';
import { recommendationAPI, newsAPI } from '../services/api';
import {
  ShieldAlert, TreePine, Sun, Droplets, Wind, CheckCircle2,
  AlertTriangle, ArrowUpRight, Newspaper, ExternalLink, MapPin,
  RefreshCw, Search, Flame, Zap, Clock, Tag, Globe, Info
} from 'lucide-react';

// ── Category icons for interventions ─────────────────────────────────────────
function categoryIcon(cat) {
  if (!cat) return <TreePine className="w-3.5 h-3.5" />;
  const c = cat.toLowerCase();
  if (c.includes('green') || c.includes('tree') || c.includes('vegetation')) return <TreePine className="w-3.5 h-3.5 text-emerald-400" />;
  if (c.includes('cool') || c.includes('water') || c.includes('moisture')) return <Droplets className="w-3.5 h-3.5 text-sky-400" />;
  if (c.includes('solar') || c.includes('albedo') || c.includes('cool roof')) return <Sun className="w-3.5 h-3.5 text-amber-400" />;
  if (c.includes('wind') || c.includes('ventil')) return <Wind className="w-3.5 h-3.5 text-purple-400" />;
  if (c.includes('energy') || c.includes('power')) return <Zap className="w-3.5 h-3.5 text-yellow-400" />;
  return <Flame className="w-3.5 h-3.5 text-orange-400" />;
}

// ── Severity badge ────────────────────────────────────────────────────────────
function SeverityBadge({ level }) {
  const isCritical = level?.toLowerCase().includes('critical');
  return (
    <span className={`text-[10px] font-bold px-2.5 py-0.5 rounded-full uppercase tracking-wider border ${
      isCritical
        ? 'bg-rose-500/20 text-rose-400 border-rose-500/30'
        : 'bg-amber-500/20 text-amber-400 border-amber-500/30'
    }`}>
      {level || 'Moderate'}
    </span>
  );
}

// ── News category badge ───────────────────────────────────────────────────────
function NewsBadge({ category }) {
  const colors = {
    'Urban Infrastructure': 'bg-blue-500/15 text-blue-400 border-blue-500/25',
    'Green Infrastructure': 'bg-emerald-500/15 text-emerald-400 border-emerald-500/25',
    'Heat Alert': 'bg-rose-500/15 text-rose-400 border-rose-500/25',
    'Water Management': 'bg-sky-500/15 text-sky-400 border-sky-500/25',
    'Energy': 'bg-yellow-500/15 text-yellow-400 border-yellow-500/25',
    'Policy': 'bg-purple-500/15 text-purple-400 border-purple-500/25',
  };
  const cls = colors[category] || 'bg-orange-500/15 text-orange-400 border-orange-500/25';
  return (
    <span className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold font-mono ${cls}`}>
      {category || 'Urban Infrastructure'}
    </span>
  );
}

export default function MitigationRecommendations() {
  const [activeTab, setActiveTab] = useState('interventions');
  const [recommendations, setRecommendations] = useState([]);
  const [newsEvents, setNewsEvents] = useState([]);
  const [regionFilter, setRegionFilter] = useState('ALL');
  const [searchQuery, setSearchQuery] = useState('');
  const [loading, setLoading] = useState(true);
  const [newsLoading, setNewsLoading] = useState(true);
  const [newsRefreshing, setNewsRefreshing] = useState(false);
  const [newsError, setNewsError] = useState(null);
  const [newsMeta, setNewsMeta] = useState({ live: false, fetched_at: null, extraction_status: {}, errors: [] });

  useEffect(() => {
    // Load recommendations
    recommendationAPI.getForPrediction('run_pune_2025_baseline')
      .then(res => {
        if (res.data?.success && res.data.recommendation_list) {
          setRecommendations(res.data.recommendation_list);
        }
      })
      .catch(() => {})
      .finally(() => setLoading(false));

    // Load news events
    newsAPI.getEvents()
      .then(res => {
        if (res.data?.success && res.data.events) {
          setNewsEvents(res.data.events);
          setNewsMeta({ live: !!res.data.live, fetched_at: res.data.fetched_at, extraction_status: res.data.extraction_status || {}, errors: [] });
        }
      })
      .catch(err => setNewsError('Could not load news events. The ML service may be offline.'))
      .finally(() => setNewsLoading(false));
  }, []);

  const handleRefreshNews = async () => {
    setNewsRefreshing(true);
    setNewsError(null);
    try {
      const res = await newsAPI.refresh();
      if (res.data?.success && res.data.events) {
        setNewsEvents(res.data.events);
        setNewsMeta({ live: !!res.data.live, fetched_at: res.data.fetched_at, extraction_status: res.data.extraction_status || {}, errors: res.data.errors || [] });
      } else {
        setNewsError(res.data?.message || 'Live news query returned no data.');
      }
    } catch (err) {
      setNewsError(`Live news query failed: ${err.response?.data?.message || err.message}. Check that the ML service is running and the API keys are set.`);
    } finally {
      setNewsRefreshing(false);
    }
  };

  // Filter news
  const filteredNews = newsEvents.filter(item => {
    const matchesRegion = regionFilter === 'ALL' || item.city_wide ||
      item.analysis_region_ids?.includes(parseInt(regionFilter.replace('R', ''), 10));
    const matchesSearch = !searchQuery || [item.title, item.description, item.category, item.location_description]
      .some(f => f?.toLowerCase().includes(searchQuery.toLowerCase()));
    return matchesRegion && matchesSearch;
  });

  const TABS = [
    { id: 'interventions', label: 'Targeted Interventions', Icon: TreePine, count: recommendations.length },
    { id: 'news',          label: 'News Extractor',          Icon: Newspaper, count: newsEvents.length },
  ];

  return (
    <div className="flex-1 flex flex-col min-h-screen bg-slate-900">
      <Navbar title="Pune Urban Heat Mitigation & Ground Evidence Platform" />

      <main className="p-6 space-y-6 max-w-7xl mx-auto w-full">

        {/* ── Page header ──────────────────────────────────────────────────── */}
        <div className="p-5 rounded-2xl bg-slate-950/80 border border-slate-800 flex flex-wrap items-center justify-between gap-4 shadow-xl">
          <div className="flex items-center gap-4">
            <div className="p-3 rounded-xl bg-orange-500/15 text-orange-400">
              <ShieldAlert className="w-6 h-6" />
            </div>
            <div>
              <h2 className="text-lg font-black text-white">Pune Cooling Roadmap & Ground Intelligence</h2>
              <p className="text-xs text-slate-400 mt-0.5">
                AI-generated mitigation strategies from SHAP attribution · Real-world infrastructure news via Serper search
              </p>
            </div>
          </div>

          {/* Tab switcher */}
          <div className="flex items-center p-1 rounded-xl bg-slate-900 border border-slate-800 text-xs font-semibold gap-1">
            {TABS.map(({ id, label, Icon, count }) => (
              <button
                key={id}
                onClick={() => setActiveTab(id)}
                className={`px-4 py-2 rounded-lg transition-all flex items-center gap-2 ${
                  activeTab === id
                    ? 'bg-orange-500 text-white shadow-md'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800'
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                {label}
                {count > 0 && (
                  <span className={`px-1.5 py-0.5 rounded-full text-[10px] font-bold ${
                    activeTab === id ? 'bg-white/20 text-white' : 'bg-slate-800 text-slate-400'
                  }`}>{count}</span>
                )}
              </button>
            ))}
          </div>
        </div>

        {/* ════════════════════════════════════════════════════════════════
            TAB 1 — TARGETED INTERVENTIONS
        ════════════════════════════════════════════════════════════════ */}
        {activeTab === 'interventions' && (
          <div className="space-y-6">
            {loading ? (
              <div className="flex items-center justify-center h-48 text-slate-500">
                <RefreshCw className="w-6 h-6 animate-spin mr-3 text-orange-400" />
                Loading AI-generated cooling strategies…
              </div>
            ) : recommendations.length === 0 ? (
              <div className="p-8 rounded-2xl bg-slate-950/80 border border-slate-800 text-center">
                <Info className="w-10 h-10 text-slate-600 mx-auto mb-3" />
                <p className="text-slate-400 text-sm">No recommendations loaded yet.</p>
                <p className="text-slate-500 text-xs mt-1">Start the FastAPI ML service and trigger a prediction run first.</p>
              </div>
            ) : (
              recommendations.map((rec, idx) => (
                <div key={idx} className="p-6 rounded-2xl bg-slate-950/80 border border-slate-800 shadow-xl space-y-5">
                  {/* Region header */}
                  <div className="flex flex-wrap items-start justify-between gap-3 pb-4 border-b border-slate-800">
                    <div>
                      <div className="flex items-center gap-3">
                        <h3 className="text-base font-black text-white">{rec.region_id}</h3>
                        <SeverityBadge level={rec.severity_level} />
                      </div>
                      <p className="text-xs text-slate-400 mt-1">
                        Mean Predicted LST:{' '}
                        <strong className="text-white font-mono">{rec.mean_predicted_lst_C}°C</strong>
                        {rec.forecast_minus_2024_C != null && (
                          <> (<span className="text-rose-400 font-mono">+{rec.forecast_minus_2024_C}°C</span> anomaly vs 2024)</>
                        )}
                      </p>
                    </div>
                    <div className="flex flex-wrap gap-1.5 items-center">
                      <span className="text-[11px] text-slate-500 mr-1">Top SHAP Drivers:</span>
                      {rec.key_drivers?.map((d, i) => (
                        <span key={i} className="px-2 py-0.5 rounded bg-slate-900 border border-slate-700 font-mono text-[10px] text-orange-300">
                          {d}
                        </span>
                      ))}
                    </div>
                  </div>

                  {/* LLM reasoning (only when an LLM key is configured and the model answered) */}
                  {(rec.llm_diagnosis || rec.llm_key_findings?.length > 0 || rec.llm_recommendations?.length > 0) && (
                    <div className="p-4 rounded-xl bg-indigo-500/5 border border-indigo-500/25 space-y-2">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-bold text-indigo-300 flex items-center gap-1.5">
                          <Zap className="w-3.5 h-3.5" /> AI analysis
                        </span>
                        {rec.llm_model && <span className="text-[10px] font-mono text-slate-400">{rec.llm_model}</span>}
                      </div>
                      {rec.llm_diagnosis && (
                        <p className="text-[12px] text-slate-200 leading-relaxed">
                          <strong className="text-indigo-200">Diagnosis: </strong>{rec.llm_diagnosis}
                        </p>
                      )}
                      {rec.llm_key_findings?.length > 0 && (
                        <ul className="text-[11px] text-slate-400 space-y-0.5 list-disc pl-5">
                          {rec.llm_key_findings.map((t, i) => <li key={i}>{t}</li>)}
                        </ul>
                      )}
                      {rec.llm_priority && (
                        <p className="text-[11px] text-indigo-200"><strong>Priority:</strong> {rec.llm_priority}</p>
                      )}
                      {rec.llm_recommendations?.length > 0 && (
                        <ul className="text-[12px] text-slate-300 space-y-1 list-disc pl-5">
                          {rec.llm_recommendations.map((t, i) => <li key={i}>{t}</li>)}
                        </ul>
                      )}
                      <p className="text-[10px] text-slate-500">
                        LLM-generated from the regional LST and SHAP summary; check against the model evidence before acting.
                        Any °C reduction quoted here is the LLM's guess — use the Cooling Simulator / Optimal Plan for modelled estimates.
                      </p>
                    </div>
                  )}

                  {/* Intervention cards grid */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {rec.recommended_interventions?.map((it, i) => (
                      <div key={i} className="p-4 rounded-xl bg-slate-900/90 border border-slate-800 flex flex-col justify-between space-y-3 hover:border-orange-500/40 transition-colors">
                        <div>
                          <div className="flex items-center justify-between mb-2">
                            <span className="text-xs font-bold text-orange-400 flex items-center gap-1.5">
                              {categoryIcon(it.category)}
                              {it.category}
                            </span>
                            <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700">
                              {it.confidence}
                            </span>
                          </div>
                          <p className="text-sm text-slate-200 font-medium leading-relaxed">
                            {it.suggested_intervention}
                          </p>
                          <p className="text-[11px] text-slate-400 mt-2 leading-normal">
                            <strong className="text-slate-300">Mechanism: </strong>{it.why_it_helps}
                          </p>
                        </div>
                        <div className="pt-3 border-t border-slate-800 space-y-1">
                          <div className="text-emerald-400 font-semibold text-[11px] flex items-center gap-1">
                            <ArrowUpRight className="w-3.5 h-3.5" />
                            {it.expected_direction}
                          </div>
                          <div className="text-slate-500 text-[10px]">
                            <strong className="text-slate-400">Limitations: </strong>{it.limitations}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ))
            )}
          </div>
        )}

        {/* ════════════════════════════════════════════════════════════════
            TAB 2 — NEWS EXTRACTOR & GROUND EVIDENCE
        ════════════════════════════════════════════════════════════════ */}
        {activeTab === 'news' && (
          <div className="space-y-5">

            {/* Controls bar */}
            <div className="p-4 rounded-2xl bg-slate-950/80 border border-slate-800 flex flex-wrap items-center justify-between gap-3 text-xs">
              <div className="flex items-center gap-3 flex-wrap">
                {/* Search */}
                <div className="flex items-center gap-2 bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5">
                  <Search className="w-3.5 h-3.5 text-slate-500" />
                  <input
                    type="text"
                    placeholder="Search news articles…"
                    value={searchQuery}
                    onChange={e => setSearchQuery(e.target.value)}
                    className="bg-transparent text-slate-200 placeholder-slate-500 outline-none w-44 text-xs"
                  />
                </div>

                {/* Region filter */}
                <div className="flex items-center gap-2">
                  <MapPin className="w-3.5 h-3.5 text-orange-400" />
                  <select
                    value={regionFilter}
                    onChange={e => setRegionFilter(e.target.value)}
                    className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-slate-200 font-mono focus:outline-none focus:border-orange-500"
                  >
                    <option value="ALL">All Regions (City-Wide)</option>
                    {[1,2,3,4,5,6,7,8].map(r => (
                      <option key={r} value={`R${r}`}>Region R{r}</option>
                    ))}
                  </select>
                </div>

                <span className="text-slate-500 font-mono">
                  {filteredNews.length} / {newsEvents.length} articles
                </span>
              </div>

              {/* Refresh button */}
              <button
                onClick={handleRefreshNews}
                disabled={newsRefreshing}
                className="px-4 py-2 rounded-xl bg-orange-500/20 hover:bg-orange-500/30 text-orange-400 font-bold flex items-center gap-2 transition-colors border border-orange-500/30 disabled:opacity-50"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${newsRefreshing ? 'animate-spin' : ''}`} />
                {newsRefreshing ? 'Querying Serper + LLM…' : 'Live Re-Query News'}
              </button>
            </div>

            {/* Status: live or curated, when, how many sources kept / dropped, errors */}
            {(() => {
              const st = newsMeta.extraction_status || {};
              if (newsRefreshing) {
                return (
                  <div className="p-4 rounded-xl bg-sky-500/10 border border-sky-500/30 text-xs text-sky-200 flex items-start gap-3">
                    <RefreshCw className="w-4 h-4 animate-spin mt-0.5 flex-shrink-0" />
                    <span>Searching trusted news and government sources (last 2 years), then the LLM extracts events and each place is mapped to a region.
                      This takes about <strong>1–3 minutes</strong> on the free models — keep this page open.</span>
                  </div>
                );
              }
              return newsMeta.live ? (
                <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-xs text-emerald-200 space-y-1.5">
                  <div className="flex items-center gap-2 font-semibold text-emerald-300">
                    <CheckCircle2 className="w-4 h-4" /> Live news · fetched {newsMeta.fetched_at?.replace('T', ' ')}
                  </div>
                  <div className="flex flex-wrap gap-x-4 gap-y-1 text-emerald-200/90">
                    {st.search_hits != null && <span>{st.search_hits} search results</span>}
                    {st.rejected_social_media != null && <span>{st.rejected_social_media} social-media posts dropped</span>}
                    {st.rejected_untrusted_domain != null && <span>{st.rejected_untrusted_domain} other sites dropped</span>}
                    {st.kept_results != null && <span>{st.kept_results} trusted articles read</span>}
                    {st.events_with_verified_url != null && <span>{st.events_with_verified_url} events with verified links</span>}
                    {st.mapped_to_region != null && <span>{st.mapped_to_region} placed on a region</span>}
                    {st.model && <span className="font-mono">{[].concat(st.model).join(', ')}</span>}
                    {st.window && <span>window {st.window}</span>}
                  </div>
                </div>
              ) : (
                <div className="p-4 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-start gap-3 text-xs text-amber-200">
                  <AlertTriangle className="w-4 h-4 text-amber-400 mt-0.5 flex-shrink-0" />
                  <div>
                    <strong className="text-amber-400">Showing curated reference events (not live news)</strong>
                    <p className="mt-1 text-amber-300/80">
                      Real Pune heat themes without verified article links. Click <strong className="text-white">Live Re-Query News</strong> to search
                      trusted news and government sources (Serper) and structure the results with the LLM. Needs <code className="bg-amber-900/40 px-1 rounded">SERPER_API_KEY</code> and
                      an LLM key in <code className="bg-amber-900/40 px-1 rounded">ml-service/.env</code>.
                    </p>
                  </div>
                </div>
              );
            })()}

            {newsMeta.errors?.length > 0 && (
              <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs space-y-1">
                <div className="flex items-center gap-2 font-semibold"><AlertTriangle className="w-4 h-4" /> Last refresh reported problems</div>
                {newsMeta.errors.slice(0, 4).map((e, i) => <div key={i} className="font-mono text-[11px] break-all">• {e}</div>)}
              </div>
            )}

            {/* Error banner */}
            {newsError && (
              <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-400 text-sm flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 flex-shrink-0" />
                {newsError}
              </div>
            )}

            {/* Loading state */}
            {newsLoading ? (
              <div className="flex items-center justify-center h-48 text-slate-500">
                <RefreshCw className="w-6 h-6 animate-spin mr-3 text-orange-400" />
                Fetching news events from ML service…
              </div>
            ) : filteredNews.length === 0 ? (
              <div className="p-10 rounded-2xl bg-slate-950/80 border border-slate-800 text-center">
                <Newspaper className="w-12 h-12 text-slate-700 mx-auto mb-4" />
                <p className="text-slate-400 font-semibold">No news articles found.</p>
                <p className="text-slate-500 text-xs mt-2">
                  {newsEvents.length === 0
                    ? 'Click "Live Re-Query News" to fetch articles from Serper API.'
                    : 'Try clearing your search filters.'}
                </p>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
                {filteredNews.map((event, idx) => (
                  <div
                    key={idx}
                    className="p-5 rounded-2xl bg-slate-950/90 border border-slate-800 flex flex-col justify-between shadow-lg space-y-3 hover:border-orange-500/40 transition-colors"
                  >
                    <div>
                      {/* Meta row */}
                      <div className="flex items-center justify-between mb-3">
                        <NewsBadge category={event.category} />
                        <span className="text-slate-500 font-mono text-[10px] flex items-center gap-1">
                          <Clock className="w-3 h-3" />
                          {event.publication_date || event.event_date || '2024–2025'}
                        </span>
                      </div>

                      {/* Title */}
                      <h4 className="font-bold text-sm text-white leading-snug">
                        {event.title}
                      </h4>

                      {/* Description */}
                      <p className="text-xs text-slate-300 mt-2 leading-relaxed line-clamp-3">
                        {event.description}
                      </p>

                      {/* Environmental relevance box */}
                      {event.potential_environmental_relevance && (
                        <div className="mt-3 p-2.5 rounded-lg bg-slate-900 border border-orange-500/15 text-[11px] text-slate-300">
                          <span className="font-bold text-orange-400">🌡 Heat Relevance: </span>
                          {event.potential_environmental_relevance}
                        </div>
                      )}
                    </div>

                    {/* Footer */}
                    <div className="pt-3 border-t border-slate-800/80 flex items-center justify-between gap-2 flex-wrap">
                      <div className="flex items-center gap-1.5 text-[11px] text-slate-400 flex-wrap">
                        <MapPin className="w-3.5 h-3.5 text-slate-500 flex-shrink-0" />
                        <span>{event.location_description || 'Pune City-Wide'}</span>
                        {event.analysis_region_ids?.length > 0 && (
                          <span className="font-mono text-orange-300 text-[10px]">
                            [{event.analysis_region_ids.map(r => `R${r}`).join(', ')}]
                          </span>
                        )}
                      </div>

                      {event.source_url ? (
                        <a
                          href={event.source_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-orange-400 hover:text-orange-300 font-semibold flex items-center gap-1 text-[11px] transition-colors whitespace-nowrap"
                        >
                          <Globe className="w-3 h-3" />
                          {event.source || 'Source'}
                          <ExternalLink className="w-3 h-3" />
                        </a>
                      ) : (
                        <span className="px-2 py-0.5 rounded bg-slate-800 border border-slate-700 text-slate-500 text-[10px] flex items-center gap-1">
                          <Info className="w-3 h-3" />
                          Reference — no live link
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

      </main>
    </div>
  );
}
