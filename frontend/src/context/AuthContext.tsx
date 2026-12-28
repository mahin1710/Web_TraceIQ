import React, { createContext, useCallback, useContext, useEffect, useState } from "react";

import { authApi, User } from "@/api/auth";
import { setOnUnauthorized } from "@/api/client";
import { authStorage } from "@/lib/authStorage";

interface AuthContextValue {
  user: User | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, fullName: string) => Promise<void>;
  logout: () => Promise<void>;
  logoutAll: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  const clearAuth = useCallback(() => {
    authStorage.clear();
    setUser(null);
  }, []);

  const refreshUser = useCallback(async () => {
    if (!authStorage.getAccessToken() && !authStorage.getRefreshToken()) {
      setUser(null);
      return;
    }
    try {
      const me = await authApi.getMe();
      setUser(me);
    } catch {
      clearAuth();
    }
  }, [clearAuth]);

  useEffect(() => {
    setOnUnauthorized(() => {
      setUser(null);
    });
    refreshUser().finally(() => setIsLoading(false));
    return () => setOnUnauthorized(null);
  }, [refreshUser]);

  const login = async (email: string, password: string) => {
    const res = await authApi.login({ email, password });
    authStorage.setTokens(res.tokens.access_token, res.tokens.refresh_token);
    setUser(res.user);
  };

  const register = async (email: string, password: string, fullName: string) => {
    const res = await authApi.register({ email, password, full_name: fullName });
    authStorage.setTokens(res.tokens.access_token, res.tokens.refresh_token);
    setUser(res.user);
  };

  const logout = async () => {
    const refreshToken = authStorage.getRefreshToken();
    try {
      if (refreshToken) {
        await authApi.logout(refreshToken);
      }
    } finally {
      clearAuth();
    }
  };

  const logoutAll = async () => {
    try {
      await authApi.logoutAll();
    } finally {
      clearAuth();
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isLoading,
        isAuthenticated: Boolean(user),
        login,
        register,
        logout,
        logoutAll,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return ctx;
}
