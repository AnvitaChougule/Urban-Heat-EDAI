const axios = require('axios');

const ML_SERVICE_URL = process.env.ML_SERVICE_URL || 'http://localhost:8000';

const client = axios.create({
  baseURL: ML_SERVICE_URL,
  timeout: 120000, // 2 minutes timeout for large model inference
  headers: {
    'Content-Type': 'application/json'
  }
});

const mlClient = {
  healthCheck: async () => {
    try {
      const res = await client.get('/health');
      return res.data;
    } catch (err) {
      return { status: 'offline', error: err.message };
    }
  },

  getModelInfo: async () => {
    const res = await client.get('/model/info');
    return res.data;
  },

  getDatasetMetadata: async () => {
    const res = await client.get('/dataset/metadata');
    return res.data;
  },

  getDatasetYears: async () => {
    const res = await client.get('/dataset/years');
    return res.data;
  },

  getDatasetRegions: async () => {
    const res = await client.get('/dataset/regions');
    return res.data;
  },

  getDatasetRecords: async (params) => {
    const res = await client.get('/dataset/records', { params });
    return res.data;
  },

  runPrediction: async (payload) => {
    const res = await client.post('/predict/run', payload);
    return res.data;
  },

  getPredictionStatus: async (runId) => {
    const res = await client.get(`/predict/${runId}/status`);
    return res.data;
  },

  getPredictionSummary: async (runId) => {
    const res = await client.get(`/predict/${runId}/summary`);
    return res.data;
  },

  getMapData: async (runId, params) => {
    const res = await client.get(`/predict/${runId}/map-data`, { params });
    return res.data;
  },

  getGlobalShap: async () => {
    const res = await client.get('/shap/global');
    return res.data;
  },

  getLocalShap: async (payload) => {
    const res = await client.post('/shap/local', payload);
    return res.data;
  },

  getEnvironmentOverview: async () => {
    const res = await client.get('/environment/overview');
    return res.data;
  },

  getEnvironmentCorrelation: async (feature) => {
    const res = await client.get('/environment/correlation', { params: { feature } });
    return res.data;
  },

  getRecommendations: async (runId) => {
    // first call runs the LLM reasoning (about a minute on the free models)
    const res = await client.get(`/recommendations/${runId}`, { timeout: 600000 });
    return res.data;
  },

  getMarkdownReport: async (runId) => {
    const res = await client.get(`/reports/${runId}/markdown`);
    return res.data;
  },

  getNewsEvents: async (regionId) => {
    const res = await client.get('/news/events', { params: { region_id: regionId } });
    return res.data;
  },

  refreshNews: async () => {
    // live search + LLM extraction in batches + geocoding can take several minutes
    const res = await client.post('/news/refresh', null, { timeout: 600000 });
    return res.data;
  },

  getHeatmapData: async () => {
    const res = await client.get('/heatmap/data');
    return res.data;
  },

  getHeatmapMetrics: async () => {
    const res = await client.get('/heatmap/metrics');
    return res.data;
  }
};

module.exports = mlClient;
