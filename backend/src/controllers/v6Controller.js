const axios = require('axios');

const ML_SERVICE_URL = process.env.ML_SERVICE_URL || 'http://localhost:8000';

// The cooling simulator loads ~660k cell x date rows and 6 XGBoost models on first use, so it gets a long timeout.
const client = axios.create({ baseURL: ML_SERVICE_URL, timeout: 120000 });
const SIM_TIMEOUT_MS = parseInt(process.env.SIMULATOR_TIMEOUT_MS || '600000', 10);

function forward(res, err) {
  const status = err.response?.status || 500;
  const detail = err.response?.data?.detail || err.message;
  res.status(status).json({ success: false, message: detail });
}

const proxyGet = (path) => async (req, res) => {
  try {
    const r = await client.get(path, { params: req.query });
    res.json({ success: true, ...r.data });
  } catch (err) {
    forward(res, err);
  }
};

exports.getStatus = proxyGet('/v6/status');
exports.getHeatStress = proxyGet('/v6/heat-stress');
exports.getHotspotCells = proxyGet('/v6/hotspot-cells');
exports.getDrivers = proxyGet('/v6/drivers');
exports.getScenarios = proxyGet('/v6/scenarios');
exports.getPlan = proxyGet('/v6/plan');
exports.getValidation = proxyGet('/v6/validation');
exports.getPlanPlacement = proxyGet('/v6/plan/placement');
exports.getHeatIndex = proxyGet('/v6/heat-index');
exports.getHoldout2025 = proxyGet('/v6/holdout-2025');
exports.getHoldout2025Map = proxyGet('/v6/holdout-2025/map');
exports.getModelVsActual = proxyGet('/v6/model-vs-actual');
exports.getHeatmapInfo = proxyGet('/v6/heatmap/info');
exports.getReport = proxyGet('/v6/report');

// Pass a file (HTML report, Markdown, ZIP) through unchanged, keeping its type and download filename.
const proxyFile = (path) => async (req, res) => {
  try {
    const r = await client.get(path, { responseType: 'arraybuffer', params: req.query, timeout: 300000 });
    ['content-type', 'content-disposition'].forEach((h) => { if (r.headers[h]) res.set(h, r.headers[h]); });
    res.send(Buffer.from(r.data));
  } catch (err) {
    forward(res, err);
  }
};
exports.getReportHtml = proxyFile('/v6/report.html');
exports.getReportMd = proxyFile('/v6/report.md');
exports.getTablesZip = proxyFile('/v6/export/tables.zip');

// v6 raster heatmap PNG (rendered once by the ML service, then cached there)
exports.getHeatmapImage = async (req, res) => {
  try {
    const { season, kind } = req.params;
    const r = await client.get(`/v6/heatmap/${encodeURIComponent(season)}/${encodeURIComponent(kind)}.png`,
      { responseType: 'arraybuffer', params: req.query, timeout: 180000 });
    res.set('Content-Type', 'image/png');
    res.set('Cache-Control', 'max-age=3600');
    res.send(Buffer.from(r.data));
  } catch (err) {
    forward(res, err);
  }
};
exports.getTrends = proxyGet('/v6/trends');
exports.getSeasonalZones = proxyGet('/v6/seasonal-zones');
exports.getSimulatorOptions = proxyGet('/v6/simulator/options');
exports.getSimulatorStatus = proxyGet('/v6/simulator/status');

exports.runSimulation = async (req, res) => {
  try {
    const r = await client.post('/v6/simulator/run', req.body, { timeout: SIM_TIMEOUT_MS });
    res.json({ success: true, ...r.data });
  } catch (err) {
    forward(res, err);
  }
};
