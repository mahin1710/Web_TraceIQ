import { useQuery } from "@tanstack/react-query";
import axios from "axios";

import { apiClient } from "@/api/client";

export interface DependencyHealth {
  status: "up" | "down";
  error?: string;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  service: string;
  environment: string;
  timestamp: string;
  dependencies: {
    database: DependencyHealth;
    redis: DependencyHealth;
  };
}

export async function fetchHealth(): Promise<HealthResponse> {
  try {
    const response = await apiClient.get<HealthResponse>("/api/v1/health");
    return response.data;
  } catch (err) {
    if (axios.isAxiosError(err) && err.response?.status === 503 && err.response.data) {
      return err.response.data as HealthResponse;
    }
    throw err;
  }
}

export function useHealthQuery() {
  return useQuery({
    queryKey: ["system-health"],
    queryFn: fetchHealth,
    refetchInterval: 30000,
    retry: false,
  });
}
