import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '';

export const api = axios.create({
  baseURL: API_BASE,
  timeout: 120000,
});

export function extractErrorMessage(err) {
  return (
    err?.response?.data?.detail ||
    err?.message ||
    'An unexpected error occurred.'
  );
}

// Health & Dashboard
export const fetchHealth = async () => (await api.get('/api/health')).data;
export const fetchOllamaHealth = async () => (await api.get('/api/health/ollama')).data;
export const fetchMysqlHealth = async () => (await api.get('/api/health/mysql')).data;
export const fetchDashboard = async () => (await api.get('/api/dashboard')).data;

// Datasets
export const fetchDatasets = async () => (await api.get('/api/datasets')).data;
export const fetchDatasetDetail = async (id) => (await api.get(`/api/datasets/${id}`)).data;

export const uploadDataset = async (file, name) => {
  const formData = new FormData();
  formData.append('file', file);
  if (name) formData.append('name', name);
  return (
    await api.post('/api/datasets/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  ).data;
};

export const renameDataset = async (id, name) =>
  (await api.patch(`/api/datasets/${id}`, { name })).data;

export const deleteDataset = async (id) =>
  (await api.delete(`/api/datasets/${id}`)).data;

export const fetchDatasetPreview = async (id, page = 1, pageSize = 50) =>
  (await api.get(`/api/datasets/${id}/preview`, { params: { page, page_size: pageSize } })).data;

export const getDatasetDownloadUrl = (id) => `${API_BASE}/api/datasets/${id}/download`;

export const fetchDatasetEDA = async (id, recompute = false) =>
  (await api.get(`/api/datasets/${id}/eda`, { params: { recompute } })).data;

export const analyzeDatasetEDA = async (id) =>
  (await api.post(`/api/datasets/${id}/analyze`)).data;

export const cleanDataset = async (id, payload) =>
  (await api.post(`/api/datasets/${id}/clean`, payload)).data;

// Conversations & Analysis
export const fetchConversations = async (datasetId) =>
  (await api.get('/api/conversations', { params: datasetId ? { dataset_id: datasetId } : {} })).data;

export const createConversation = async (datasetId, title) =>
  (await api.post('/api/conversations', { dataset_id: datasetId, title })).data;

export const fetchConversationDetail = async (conversationId) =>
  (await api.get(`/api/conversations/${conversationId}`)).data;

export const deleteConversation = async (conversationId) =>
  (await api.delete(`/api/conversations/${conversationId}`)).data;

export const fetchAnalysisHistory = async (datasetId) =>
  (await api.get('/api/analysis/history', { params: datasetId ? { dataset_id: datasetId } : {} })).data;

export const askAnalyst = async (payload) =>
  (await api.post('/api/analysis/ask', payload)).data;

/**
 * Stream live LangGraph agent execution stages via Server-Sent Events (SSE).
 */
export async function streamAnalyst(payload, { onStage, onResult, onError }) {
  const response = await fetch(`${API_BASE}/api/analysis/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });

  if (!response.ok || !response.body) {
    const errText = await response.text();
    throw new Error(errText || `HTTP ${response.status}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const events = buffer.split('\n\n');
    buffer = events.pop() || '';

    for (const rawEvent of events) {
      const lines = rawEvent.split('\n');
      let eventType = 'message';
      let dataStr = '';
      for (const line of lines) {
        if (line.startsWith('event:')) {
          eventType = line.slice(6).trim();
        } else if (line.startsWith('data:')) {
          dataStr += line.slice(5).trim();
        }
      }
      if (!dataStr) continue;
      const parsed = JSON.parse(dataStr);
      if (eventType === 'stage' && onStage) onStage(parsed);
      else if (eventType === 'result' && onResult) onResult(parsed);
      else if (eventType === 'error' && onError) onError(parsed);
    }
  }
}

// Reports & Export
export const fetchReports = async (datasetId) =>
  (await api.get('/api/reports', { params: datasetId ? { dataset_id: datasetId } : {} })).data;

export const generateReport = async (payload) =>
  (await api.post('/api/reports/generate', payload)).data;

export const getReportDownloadUrl = (reportId) =>
  `${API_BASE}/api/reports/${reportId}/download`;

export const exportResultsCsv = async (columns, rows, filename = 'query_results.csv') => {
  const res = await api.post(
    '/api/reports/export-csv',
    { columns, rows, filename },
    { responseType: 'blob' }
  );
  const url = window.URL.createObjectURL(new Blob([res.data]));
  const link = document.createElement('a');
  link.href = url;
  link.setAttribute('download', filename);
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
};
