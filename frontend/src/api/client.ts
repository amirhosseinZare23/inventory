import axios, { AxiosError, type InternalAxiosRequestConfig } from "axios";

import { getOrganizationId } from "./organization";
import type { components } from "./schema";
import { clearTokens, getAccessToken, getRefreshToken, setTokens } from "./tokens";

type TokenPair = components["schemas"]["TokenPair"];

/** The single HTTP client of the app. Nginx serves the API on the same origin. */
export const api = axios.create({
  baseURL: "/api/v1",
  headers: { "Content-Type": "application/json" },
});

/** Client for endpoints outside /api/v1 (health). */
export const rootApi = axios.create({ baseURL: "/api" });

/** Called when the session cannot be refreshed any more. Set by the AuthProvider. */
let onSessionExpired: () => void = () => {};
export function setSessionExpiredHandler(handler: () => void) {
  onSessionExpired = handler;
}

api.interceptors.request.use((config) => {
  const token = getAccessToken();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  const organizationId = getOrganizationId();
  if (organizationId) config.headers["X-Organization-ID"] = String(organizationId);
  return config;
});

// Only one refresh request runs at a time; parallel 401s wait for the same promise.
let refreshing: Promise<string | null> | null = null;

export async function refreshAccessToken(): Promise<string | null> {
  const refresh = getRefreshToken();
  if (!refresh) return null;
  refreshing ??= axios
    .post<TokenPair>("/api/v1/auth/token/refresh/", { refresh })
    .then((response) => {
      setTokens(response.data);
      return response.data.access;
    })
    .catch(() => {
      clearTokens();
      return null;
    })
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

type RetriableConfig = InternalAxiosRequestConfig & { _retried?: boolean };

const NO_REFRESH_PATHS = ["/auth/token/", "/auth/token/refresh/", "/auth/register/"];

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const config = error.config as RetriableConfig | undefined;
    const isAuthCall = NO_REFRESH_PATHS.some((path) => config?.url?.startsWith(path));
    if (error.response?.status !== 401 || !config || config._retried || isAuthCall) {
      throw error;
    }
    config._retried = true;
    const access = await refreshAccessToken();
    if (!access) {
      onSessionExpired();
      throw error;
    }
    config.headers.Authorization = `Bearer ${access}`;
    return api.request(config);
  },
);
