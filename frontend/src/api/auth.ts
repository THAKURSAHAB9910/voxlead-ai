import apiClient from './client';

export const authApi = {
  register: (data: { organization_name: string; email: string; password: string; full_name: string }) =>
    apiClient.post('/auth/register', data),
  login: (email: string, password: string) => apiClient.post('/auth/login', { email, password }),
  logout: () => apiClient.post('/auth/logout'),
  me: () => apiClient.get('/auth/me'),
  refresh: (refresh_token: string) => apiClient.post('/auth/refresh', { refresh_token }),
  updateMe: (data: { full_name?: string; email?: string }) => apiClient.put('/auth/me', data),
  changePassword: (current_password: string, new_password: string) =>
    apiClient.post('/auth/change-password', { current_password, new_password }),
};
