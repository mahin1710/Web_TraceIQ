import axios from "axios";

import { apiClient } from "@/api/client";

export interface User {
  id: string;
  email: string;
  full_name: string;
  job_title: string | null;
  is_active: boolean;
  is_verified: boolean;
  is_superadmin: boolean;
  last_login_at: string | null;
  created_at: string;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface AuthResponse {
  user: User;
  tokens: TokenPair;
}

export interface SessionItem {
  id: string;
  user_agent: string | null;
  ip_address: string | null;
  created_at: string;
  last_used_at: string | null;
  expires_at: string;
  is_current: boolean;
}

export interface MessageResponse {
  message: string;
}

export function getApiErrorMessage(err: unknown, fallback = "Something went wrong."): string {
  if (axios.isAxiosError(err)) {
    const data = err.response?.data as
      | { error?: { message?: string; details?: Array<{ msg?: string }> } }
      | undefined;
    if (data?.error?.details && Array.isArray(data.error.details) && data.error.details[0]?.msg) {
      return data.error.details[0].msg;
    }
    if (data?.error?.message) {
      return data.error.message;
    }
    if (err.message) {
      return err.message;
    }
  }
  if (err instanceof Error) return err.message;
  return fallback;
}

export const authApi = {
  async register(payload: { email: string; password: string; full_name: string }): Promise<AuthResponse> {
    const { data } = await apiClient.post<AuthResponse>("/api/v1/auth/register", payload);
    return data;
  },
  async login(payload: { email: string; password: string }): Promise<AuthResponse> {
    const { data } = await apiClient.post<AuthResponse>("/api/v1/auth/login", payload);
    return data;
  },
  async logout(refreshToken: string): Promise<MessageResponse> {
    const { data } = await apiClient.post<MessageResponse>("/api/v1/auth/logout", {
      refresh_token: refreshToken,
    });
    return data;
  },
  async logoutAll(): Promise<MessageResponse> {
    const { data } = await apiClient.post<MessageResponse>("/api/v1/auth/logout-all");
    return data;
  },
  async getMe(): Promise<User> {
    const { data } = await apiClient.get<User>("/api/v1/auth/me");
    return data;
  },
  async updateProfile(payload: { full_name?: string; job_title?: string }): Promise<User> {
    const { data } = await apiClient.patch<User>("/api/v1/auth/me", payload);
    return data;
  },
  async changePassword(payload: { current_password: string; new_password: string }): Promise<MessageResponse> {
    const { data } = await apiClient.post<MessageResponse>("/api/v1/auth/change-password", payload);
    return data;
  },
  async requestEmailVerification(): Promise<MessageResponse> {
    const { data } = await apiClient.post<MessageResponse>("/api/v1/auth/verify-email/request");
    return data;
  },
  async confirmEmailVerification(token: string): Promise<User> {
    const { data } = await apiClient.post<User>("/api/v1/auth/verify-email/confirm", { token });
    return data;
  },
  async forgotPassword(email: string): Promise<MessageResponse> {
    const { data } = await apiClient.post<MessageResponse>("/api/v1/auth/forgot-password", { email });
    return data;
  },
  async resetPassword(payload: { token: string; new_password: string }): Promise<MessageResponse> {
    const { data } = await apiClient.post<MessageResponse>("/api/v1/auth/reset-password", payload);
    return data;
  },
  async listSessions(): Promise<SessionItem[]> {
    const { data } = await apiClient.get<SessionItem[]>("/api/v1/auth/sessions");
    return data;
  },
  async revokeSession(sessionId: string): Promise<MessageResponse> {
    const { data } = await apiClient.delete<MessageResponse>(`/api/v1/auth/sessions/${sessionId}`);
    return data;
  },
};
