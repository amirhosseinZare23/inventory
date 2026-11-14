import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { api, refreshAccessToken, setSessionExpiredHandler } from "@/api/client";
import type { components } from "@/api/schema";
import { clearTokens, getRefreshToken, setTokens } from "@/api/tokens";

export type CurrentUser = components["schemas"]["Me"];
type TokenPair = components["schemas"]["TokenPair"];

type AuthContextValue = {
  user: CurrentUser | null;
  /** True until the stored session has been checked on page load. */
  initializing: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  reloadUser: () => Promise<CurrentUser | null>;
  setUser: (user: CurrentUser) => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUserState] = useState<CurrentUser | null>(null);
  const [initializing, setInitializing] = useState(true);
  const queryClient = useQueryClient();
  const { i18n } = useTranslation();

  const applyUser = useCallback(
    (next: CurrentUser | null) => {
      setUserState(next);
      // After login the UI switches to the language saved in the profile.
      if (next?.preferred_language && next.preferred_language !== i18n.language) {
        void i18n.changeLanguage(next.preferred_language);
      }
    },
    [i18n],
  );

  const reloadUser = useCallback(async () => {
    try {
      const response = await api.get<CurrentUser>("/users/me/");
      applyUser(response.data);
      return response.data;
    } catch {
      applyUser(null);
      return null;
    }
  }, [applyUser]);

  const endSession = useCallback(() => {
    clearTokens();
    setUserState(null);
    queryClient.clear();
  }, [queryClient]);

  // Restore the session from the stored refresh token on page load.
  useEffect(() => {
    setSessionExpiredHandler(endSession);
    const restore = async () => {
      if (getRefreshToken() && (await refreshAccessToken())) {
        await reloadUser();
      }
      setInitializing(false);
    };
    void restore();
  }, [endSession, reloadUser]);

  const login = useCallback(
    async (email: string, password: string) => {
      const response = await api.post<TokenPair>("/auth/token/", { email, password });
      setTokens(response.data);
      await reloadUser();
    },
    [reloadUser],
  );

  const logout = useCallback(async () => {
    const refresh = getRefreshToken();
    try {
      if (refresh) await api.post("/auth/logout/", { refresh });
    } catch {
      // The session ends locally even if the server call fails.
    }
    endSession();
  }, [endSession]);

  const value = useMemo(
    () => ({ user, initializing, login, logout, reloadUser, setUser: applyUser }),
    [user, initializing, login, logout, reloadUser, applyUser],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}
