import { apiClient } from "@/api/client";

export type PlatformType = "python" | "fastapi" | "django" | "generic_http";
export type ProjectStatus = "active" | "archived";

export interface EnvironmentItem {
  id: string;
  project_id: string;
  name: string;
  is_default: boolean;
  created_at: string;
}

export interface ProjectItem {
  id: string;
  organization_id: string;
  name: string;
  slug: string;
  description: string | null;
  platform: PlatformType;
  status: ProjectStatus;
  environments: EnvironmentItem[];
  active_key_count: number;
  created_at: string;
  updated_at: string;
}

export interface APIKeyItem {
  id: string;
  project_id: string;
  environment_id: string;
  environment_name: string;
  name: string;
  key_prefix: string;
  scopes: string[];
  is_active: boolean;
  last_used_at: string | null;
  revoked_at: string | null;
  created_at: string;
}

export interface APIKeyCreatedResponse {
  api_key: APIKeyItem;
  raw_key: string;
}

export interface IntegrationGuide {
  project_id: string;
  project_slug: string;
  platform: PlatformType;
  ingest_endpoint: string;
  install_command: string;
  code_snippet: string;
}

export const projectsApi = {
  async list(orgId: string, includeArchived = false): Promise<ProjectItem[]> {
    const { data } = await apiClient.get<ProjectItem[]>(`/api/v1/orgs/${orgId}/projects`, {
      params: { include_archived: includeArchived },
    });
    return data;
  },
  async create(
    orgId: string,
    payload: { name: string; slug?: string; description?: string; platform: PlatformType }
  ): Promise<ProjectItem> {
    const { data } = await apiClient.post<ProjectItem>(`/api/v1/orgs/${orgId}/projects`, payload);
    return data;
  },
  async get(projectId: string): Promise<ProjectItem> {
    const { data } = await apiClient.get<ProjectItem>(`/api/v1/projects/${projectId}`);
    return data;
  },
  async update(
    projectId: string,
    payload: { name?: string; slug?: string; description?: string; platform?: PlatformType }
  ): Promise<ProjectItem> {
    const { data } = await apiClient.patch<ProjectItem>(`/api/v1/projects/${projectId}`, payload);
    return data;
  },
  async archive(projectId: string): Promise<ProjectItem> {
    const { data } = await apiClient.post<ProjectItem>(`/api/v1/projects/${projectId}/archive`);
    return data;
  },
  async unarchive(projectId: string): Promise<ProjectItem> {
    const { data } = await apiClient.post<ProjectItem>(`/api/v1/projects/${projectId}/unarchive`);
    return data;
  },
  async remove(projectId: string): Promise<{ message: string }> {
    const { data } = await apiClient.delete<{ message: string }>(`/api/v1/projects/${projectId}`);
    return data;
  },
  async createEnvironment(
    projectId: string,
    payload: { name: string; is_default?: boolean }
  ): Promise<EnvironmentItem> {
    const { data } = await apiClient.post<EnvironmentItem>(
      `/api/v1/projects/${projectId}/environments`,
      payload
    );
    return data;
  },
  async deleteEnvironment(projectId: string, envId: string): Promise<{ message: string }> {
    const { data } = await apiClient.delete<{ message: string }>(
      `/api/v1/projects/${projectId}/environments/${envId}`
    );
    return data;
  },
  async listApiKeys(projectId: string): Promise<APIKeyItem[]> {
    const { data } = await apiClient.get<APIKeyItem[]>(`/api/v1/projects/${projectId}/api-keys`);
    return data;
  },
  async createApiKey(
    projectId: string,
    payload: { name: string; environment_id: string }
  ): Promise<APIKeyCreatedResponse> {
    const { data } = await apiClient.post<APIKeyCreatedResponse>(
      `/api/v1/projects/${projectId}/api-keys`,
      payload
    );
    return data;
  },
  async revokeApiKey(projectId: string, keyId: string): Promise<APIKeyItem> {
    const { data } = await apiClient.post<APIKeyItem>(
      `/api/v1/projects/${projectId}/api-keys/${keyId}/revoke`
    );
    return data;
  },
  async rotateApiKey(projectId: string, keyId: string): Promise<APIKeyCreatedResponse> {
    const { data } = await apiClient.post<APIKeyCreatedResponse>(
      `/api/v1/projects/${projectId}/api-keys/${keyId}/rotate`
    );
    return data;
  },
  async getIntegrationGuide(projectId: string): Promise<IntegrationGuide> {
    const { data } = await apiClient.get<IntegrationGuide>(
      `/api/v1/projects/${projectId}/integration`
    );
    return data;
  },
};
