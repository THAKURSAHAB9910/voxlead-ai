import apiClient from './client';

export const knowledgeApi = {
  listDocuments: (params?: Record<string, any>) => apiClient.get('/knowledge/documents', { params }),
  getDocument: (id: string) => apiClient.get(`/knowledge/documents/${id}`),
  uploadDocument: (file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return apiClient.post('/knowledge/documents', fd, { headers: { 'Content-Type': 'multipart/form-data' } });
  },
  deleteDocument: (id: string) => apiClient.delete(`/knowledge/documents/${id}`),
  reindex: (id: string) => apiClient.post(`/knowledge/reindex/${id}`),
  query: (query: string, top_k = 5) => apiClient.post('/knowledge/query', { query, top_k }),
};
