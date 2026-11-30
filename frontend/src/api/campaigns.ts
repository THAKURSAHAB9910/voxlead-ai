import apiClient from './client';

export const campaignsApi = {
  list: (params?: Record<string, any>) => apiClient.get('/campaigns', { params }),
  get: (id: string) => apiClient.get(`/campaigns/${id}`),
  create: (data: any) => apiClient.post('/campaigns', data),
  update: (id: string, data: any) => apiClient.put(`/campaigns/${id}`, data),
  start: (id: string) => apiClient.post(`/campaigns/${id}/start`),
  pause: (id: string) => apiClient.post(`/campaigns/${id}/pause`),
  complete: (id: string) => apiClient.post(`/campaigns/${id}/complete`),
  addLeads: (id: string, lead_ids: string[]) => apiClient.post(`/campaigns/${id}/leads`, { lead_ids }),
};
