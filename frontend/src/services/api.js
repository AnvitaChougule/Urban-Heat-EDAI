import axios from 'axios';

const api = axios.create({
  baseURL: '/api',
  timeout: 60000,
  headers: {
    'Content-Type': 'application/json'
  }
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response && error.response.status === 401) {
      // Clear token if expired
      localStorage.removeItem('token');
      localStorage.removeItem('user');
    }
    return Promise.reject(error);
  }
);

export const authAPI = {
  login: (data) => api.post('/auth/login', data),
  register: (data) => api.post('/auth/register', data),
  getMe: () => api.get('/auth/me')
};

export const dashboardAPI = {
  getOverview: () => api.get('/dashboard/overview')
};

export const datasetAPI = {
  getMetadata: () => api.get('/dataset/metadata'),
  getYears: () => api.get('/dataset/years'),
  getRegions: () => api.get('/dataset/regions'),
  getRecords: (params) => api.get('/dataset/records', { params })
};

export const predictionAPI = {
  run: (data) => api.post('/predictions/run', data),
  list: () => api.get('/predictions'),
  getStatus: (id) => api.get(`/predictions/${id}/status`),
  getSummary: (id) => api.get(`/predictions/${id}/summary`),
  getMapData: (id, params) => api.get(`/predictions/${id}/map-data`, { params })
};

export const shapAPI = {
  getGlobal: () => api.get('/shap/global'),
  getLocal: (data) => api.post('/shap/local', data)
};

export const environmentAPI = {
  getOverview: () => api.get('/environment/overview'),
  getCorrelation: (feature) => api.get('/environment/correlation', { params: { feature } }),
  getFeatures: () => api.get('/environment/features')
};

export const recommendationAPI = {
  getForPrediction: (id) => api.get(`/recommendations/${id}`, { timeout: 600000 })
};

export const reportAPI = {
  getMarkdown: (id) => api.get(`/reports/${id}`),
  downloadMarkdown: (id) => `/api/reports/${id}/download`
};

export const newsAPI = {
  getEvents: (region_id) => api.get('/news', { params: { region_id } }),
  refresh: () => api.post('/news/refresh', null, { timeout: 600000 })
};

export const heatmapAPI = {
  getData: () => api.get('/heatmap/data'),
  getMetrics: () => api.get('/heatmap/metrics'),
  forecastImageUrl: () => '/api/heatmap/forecast',
  observedImageUrl: () => '/api/heatmap/observed',
  comparisonImageUrl: () => '/api/heatmap/comparison'
};

export const v6API = {
  getStatus: () => api.get('/v6/status'),
  getHeatStress: (season) => api.get('/v6/heat-stress', { params: { season } }),
  getHotspotCells: (season, max_points = 12000) => api.get('/v6/hotspot-cells', { params: { season, max_points } }),
  getDrivers: () => api.get('/v6/drivers'),
  getScenarios: () => api.get('/v6/scenarios'),
  getPlan: () => api.get('/v6/plan'),
  getValidation: () => api.get('/v6/validation'),
  getPlanPlacement: (params) => api.get('/v6/plan/placement', { params }),
  getHeatIndex: (year) => api.get('/v6/heat-index', { params: { year } }),
  getHoldout2025: () => api.get('/v6/holdout-2025'),
  getHoldout2025Map: (max_points = 15000, season, region) => api.get('/v6/holdout-2025/map', { params: { max_points, season, region } }),
  getHeatmapInfo: () => api.get('/v6/heatmap/info'),
  getReport: () => api.get('/v6/report', { timeout: 300000 }),
  reportHtmlUrl: (download = false) => `/api/v6/report.html${download ? '?download=true' : ''}`,
  reportMdUrl: () => '/api/v6/report.md',
  tablesZipUrl: () => '/api/v6/export/tables.zip',
  heatmapImageUrl: (season, kind) => `/api/v6/heatmap/${encodeURIComponent(season)}/${kind}.png`,
  getModelVsActual: () => api.get('/v6/model-vs-actual'),
  getTrends: (year) => api.get('/v6/trends', { params: { year } }),
  getSeasonalZones: (year) => api.get('/v6/seasonal-zones', { params: { year } }),
  getSimulatorOptions: () => api.get('/v6/simulator/options'),
  getSimulatorStatus: () => api.get('/v6/simulator/status'),
  // First run waits for the model + season rows to load, so allow up to 10 minutes.
  runSimulation: (payload) => api.post('/v6/simulator/run', payload, { timeout: 600000 })
};

export default api;
