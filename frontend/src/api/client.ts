import axios from 'axios';
import type { InternalAxiosRequestConfig } from 'axios';
import type { TokenResponse } from '../types';

const API_BASE = import.meta.env.VITE_API_URL || '/api/v1';

const client = axios.create({
  baseURL: API_BASE,
  headers: { 'Content-Type': 'application/json' },
});

type SessionRequest = InternalAxiosRequestConfig & { session?: string; retried?: boolean };
const sessionKey = 'cco.session';
let pendingRefresh: { session: string; promise: Promise<void> } | undefined;

export function currentSession() {
  return localStorage.getItem(sessionKey);
}

export function installSession(tokens: TokenResponse) {
  localStorage.setItem(sessionKey, crypto.randomUUID());
  localStorage.removeItem('cco.subscription');
  storeTokens(tokens);
}

function storeTokens(tokens: TokenResponse) {
  localStorage.setItem('access_token', tokens.access_token);
  localStorage.setItem('refresh_token', tokens.refresh_token);
}

export function clearSession() {
  for (const key of [sessionKey, 'access_token', 'refresh_token', 'cco.subscription']) {
    localStorage.removeItem(key);
  }
}

function refreshSession(session: string, authorization: string): Promise<void> {
  if (pendingRefresh?.session === session) return pendingRefresh.promise;
  const refresh = async () => {
    if (localStorage.getItem(sessionKey) !== session) return;
    const access = localStorage.getItem('access_token');
    const refreshToken = localStorage.getItem('refresh_token');
    if (!access || !refreshToken || authorization !== `Bearer ${access}`) return;
    try {
      const { data } = await axios.post<TokenResponse>(`${API_BASE}/auth/refresh`, {
        refresh_token: refreshToken,
      });
      if (localStorage.getItem(sessionKey) === session) storeTokens(data);
    } catch (error) {
      if (axios.isAxiosError(error) && error.response?.status === 401
          && localStorage.getItem(sessionKey) === session) {
        clearSession();
        window.location.href = '/login';
      }
      throw error;
    }
  };
  const run = async () => {
    if (navigator.locks) await navigator.locks.request('cco.refresh', refresh);
    else await refresh();
  };
  const promise = run().finally(() => {
    if (pendingRefresh?.promise === promise) pendingRefresh = undefined;
  });
  pendingRefresh = { session, promise };
  return promise;
}

client.interceptors.request.use(async (config) => {
  const request = config as SessionRequest;
  const session = localStorage.getItem(sessionKey);
  if (request.retried && request.session !== session) throw new axios.CanceledError();
  request.session = session ?? undefined;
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
    if (localStorage.getItem(sessionKey) !== session) throw new axios.CanceledError();
    if (data.length) {
      config.params = { ...config.params, subscription_id: data[0].id };
      localStorage.setItem('cco.subscription', data[0].id);
    }
  }
  return config;
});

client.interceptors.response.use(
  (response) => {
    const session = (response.config as SessionRequest).session;
    if (session && session !== localStorage.getItem(sessionKey)) throw new axios.CanceledError();
    return response;
  },
  async (error) => {
    const original = error.config as SessionRequest | undefined;
    const session = original?.session;
    const authorization = original?.headers.get('Authorization');
    if (error.response?.status === 401 && original && !original.retried && session
        && session === localStorage.getItem(sessionKey) && typeof authorization === 'string'
        && !original.url?.startsWith('/auth/login')) {
      await refreshSession(session, authorization);
      const access = localStorage.getItem('access_token');
      if (session === localStorage.getItem(sessionKey) && access && `Bearer ${access}` !== authorization) {
        original.retried = true;
        return client(original);
      }
    }
    return Promise.reject(error);
  }
);

export async function revokeSession() {
  const refresh = localStorage.getItem('refresh_token');
  if (refresh) await axios.post(`${API_BASE}/auth/logout`, { refresh_token: refresh }, { timeout: 5000 });
}

export default client;
