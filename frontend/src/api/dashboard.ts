import apiClient from './client';

export const dashboardApi = {
  overview: () => apiClient.get('/dashboard/overview'),
};
