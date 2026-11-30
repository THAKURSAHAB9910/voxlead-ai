import apiClient from './client';

export const followupsApi = {
  list: (params?: Record<string, any>) => apiClient.get('/followups', { params }),
  get: (id: string) => apiClient.get(`/followups/${id}`),
  create: (data: any) => apiClient.post('/followups', data),
  update: (id: string, data: any) => apiClient.put(`/followups/${id}`, data),
  delete: (id: string) => apiClient.delete(`/followups/${id}`),
};
