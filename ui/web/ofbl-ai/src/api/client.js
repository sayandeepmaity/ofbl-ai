import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000/api';

const client = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor to add JWT token
client.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('accessToken');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// Response interceptor to handle token refresh
client.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;

    // Skip 401 handling for login endpoint - let the error propagate to show the error message
    const isLoginRequest = originalRequest.url?.includes('/login');
    if (isLoginRequest) {
      return Promise.reject(error);
    }

    // If 401 and not already retrying
    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true;

      const refreshToken = localStorage.getItem('refreshToken');
      if (refreshToken) {
        try {
          // Try to refresh the token
          const response = await axios.post(`${API_BASE_URL}/token/refresh/`, {
            refresh: refreshToken,
          });

          const { access } = response.data;
          localStorage.setItem('accessToken', access);

          // Retry original request with new token
          originalRequest.headers.Authorization = `Bearer ${access}`;
          return client(originalRequest);
        } catch (refreshError) {
          // Refresh failed, clear tokens and redirect to login
          localStorage.removeItem('accessToken');
          localStorage.removeItem('refreshToken');
          localStorage.removeItem('user');
          window.location.href = '/login';
          return Promise.reject(refreshError);
        }
      } else {
        // No refresh token, redirect to login
        localStorage.removeItem('accessToken');
        localStorage.removeItem('user');
        window.location.href = '/login';
      }
    }

    return Promise.reject(error);
  }
);

// API functions
export const api = {
  // Authentication
  login: (username, password) =>
    client.post('/login/', { username, password }),
  
  getForgotPasswordConfig: () =>
    client.get('/auth/forgot-password-config/'),

  // User profile
  getProfile: () =>
    client.get('/users/me/'),

  // Complaints
  getComplaints: (params = {}) =>
    client.get('/complaints/', { params }),

  getComplaint: (id) =>
    client.get(`/complaints/${id}/`),

  updateComplaintStatus: (id, status, janasunaniToken) => {
    const data = { status };
    if (janasunaniToken !== undefined) data.janasunani_token_number = janasunaniToken;
    return client.patch(`/complaints/${id}/status/`, data);
  },

  updateComplaintJanasunaniToken: (id, tokenNumber) =>
    client.patch(`/complaints/${id}/janasunani-token/`, { janasunani_token_number: tokenNumber }),

  updateComplaintNotes: (id, notes) =>
    client.patch(`/complaints/${id}/notes/`, { notes }),

  updateComplaintDepartment: (id, department) =>
    client.patch(`/complaints/${id}/department/`, { department }),

  exportComplaints: (params = {}) =>
    client.get('/complaints/export/', {
      params,
      responseType: 'blob',
    }),

  // Departments
  getDepartments: () =>
    client.get('/departments/'),

  // Localities
  getLocalities: () =>
    client.get('/localities/'),

  // User management (admin)
  getUsers: () =>
    client.get('/users/'),

  getUser: (id) =>
    client.get(`/users/${id}/`),

  createUser: (data) =>
    client.post('/users/', data),

  updateUser: (id, data) =>
    client.put(`/users/${id}/`, data),

  deleteUser: (id) =>
    client.delete(`/users/${id}/`),

  copyRoles: (targetId, sourceId) =>
    client.post(`/users/${targetId}/copy-roles-from/${sourceId}/`),

  // Roles
  getRoles: () =>
    client.get('/roles/'),

  createRole: (data) =>
    client.post('/roles/', data),

  // User roles
  getUserRoles: (userId = null) =>
    client.get('/user-roles/', { params: userId ? { user_id: userId } : {} }),

  assignRole: (data) =>
    client.post('/user-roles/', data),

  removeRole: (id) =>
    client.delete(`/user-roles/${id}/`),

  // Analytics
  getWordCloud: () =>
    client.get('/wordcloud/', { responseType: 'blob' }),

  getStatistics: (params) =>
    client.get('/statistics/', { params }),

  getUserMessageSummary: (params) =>
    client.get('/user-message-summary/', { params }),
};

export default client;
