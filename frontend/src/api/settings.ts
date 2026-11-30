import apiClient from './client';

export const settingsApi = {
  getBusiness: () => apiClient.get('/settings/business'),
  updateBusiness: (data: any) => apiClient.put('/settings/business', data),
  getOrganization: () => apiClient.get('/settings/organization'),
  updateOrganization: (data: any) => apiClient.put('/settings/organization', data),
  listUsers: (params?: Record<string, any>) => apiClient.get('/settings/users', { params }),
  inviteUser: (data: any) => apiClient.post('/settings/users/invite', data),
  deactivateUser: (userId: string) => apiClient.delete(`/settings/users/${userId}`),
};
