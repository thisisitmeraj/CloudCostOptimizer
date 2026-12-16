import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_URL || '/api/v1';

const client = axios.create({
  baseURL: API_BASE,
  headers: { 'Content-Type': 'application/json' },
});

client.interceptors.request.use(async (config) => {
  const token = localStorage.getItem('access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  const scoped = /^\/(costs|waste|recommendations|alerts|reports|budgets|forecast|intelligence|finops|workflows)(\/|$)/.test(config.url || '');
  const collection = !/\/[^/]+\/(download|acknowledge)$/.test(config.url || '')
    && !/^\/(recommendations|alerts|reports)\/[0-9a-f-]{36}/i.test(config.url || '');
  if (token && scoped && collection && !config.params?.subscription_id
      && !config.url?.includes('subscription_id=') && !config.data?.subscription_id) {
    const selectedId = localStorage.getItem('cco.subscription');
    if (selectedId) {
      config.params = { ...config.params, subscription_id: selectedId };
      return config;
    }
    const { data } = await axios.get(`${API_BASE}/subscriptions`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (data.length) {
      config.params = { ...config.params, subscription_id: data[0].id };
      localStorage.setItem('cco.subscription', data[0].id);
    }
  }
  return config;
});

client.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config;
    if (error.response?.status === 401 && !original._retry) {
      original._retry = true;
      const refreshToken = localStorage.getItem('refresh_token');
      if (refreshToken) {
        try {
          const { data } = await axios.post(`${API_BASE}/auth/refresh`, {
            refresh_token: refreshToken,
          });
          localStorage.setItem('access_token', data.access_token);
          localStorage.setItem('refresh_token', data.refresh_token);
          original.headers.Authorization = `Bearer ${data.access_token}`;
          return client(original);
        } catch {
          localStorage.removeItem('access_token');
          localStorage.removeItem('refresh_token');
          window.location.href = '/login';
        }
      }
    }
    return Promise.reject(error);
  }
);

export default client;
