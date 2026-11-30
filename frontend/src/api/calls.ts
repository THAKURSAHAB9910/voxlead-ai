import apiClient from './client';

export const callsApi = {
  list: (params?: Record<string, any>) => apiClient.get('/calls', { params }),
  get: (id: string) => apiClient.get(`/calls/${id}`),
  initiateOutbound: (lead_id: string, campaign_id?: string) =>
    apiClient.post('/calls/outbound', { lead_id, campaign_id }),
  transcript: (id: string) => apiClient.get(`/calls/${id}/transcript`),
  summary: (id: string) => apiClient.get(`/calls/${id}/summary`),
};
