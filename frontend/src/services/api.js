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
  getForPrediction: (id) => api.get(`/recommendations/${id}`)
};

export const reportAPI = {
  getMarkdown: (id) => api.get(`/reports/${id}`),
  downloadMarkdown: (id) => `/api/reports/${id}/download`
};

export const newsAPI = {
  getEvents: (region_id) => api.get('/news', { params: { region_id } }),
  refresh: () => api.post('/news/refresh')
};

export const heatmapAPI = {
  getData: () => api.get('/heatmap/data'),
  getMetrics: () => api.get('/heatmap/metrics'),
  forecastImageUrl: () => '/api/heatmap/forecast',
  observedImageUrl: () => '/api/heatmap/observed',
  comparisonImageUrl: () => '/api/heatmap/comparison'
};

export default api;
