import apiClient from './client';

export const leadsApi = {
  list: (params?: Record<string, any>) => apiClient.get('/leads', { params }),
  get: (id: string) => apiClient.get(`/leads/${id}`),
  create: (data: any) => apiClient.post('/leads', data),
  update: (id: string, data: any) => apiClient.put(`/leads/${id}`, data),
  delete: (id: string) => apiClient.delete(`/leads/${id}`),
  activity: (id: string) => apiClient.get(`/leads/${id}/activity`),
  importCsv: (file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return apiClient.post('/leads/import-csv', fd, { headers: { 'Content-Type': 'multipart/form-data' } });
  },
  exportCsv: () => apiClient.get('/leads/export/csv', { responseType: 'blob' }),
};

export const customersApi = {
  list: (params?: Record<string, any>) => apiClient.get('/customers', { params }),
  get: (id: string) => apiClient.get(`/customers/${id}`),
  create: (data: any) => apiClient.post('/customers', data),
  update: (id: string, data: any) => apiClient.put(`/customers/${id}`, data),
  delete: (id: string) => apiClient.delete(`/customers/${id}`),
};
