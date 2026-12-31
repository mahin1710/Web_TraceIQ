import { apiClient } from "@/api/client";

export type ErrorLevel = "fatal" | "error" | "warning";
export type ErrorGroupStatus = "unresolved" | "resolved" | "ignored";

export interface StackFrame {
  file_name: string;
  function_name: string;
  line_number: number | null;
  code_context: string | null;
}

export interface ErrorEventItem {
  id: string;
  project_id: string;
  group_id: string;
  environment_name: string;
  external_event_id: string | null;
  exception_type: string;
  message: string;
  level: ErrorLevel;
  stack_trace: StackFrame[];
  file_name: string | null;
  function_name: string | null;
  line_number: number | null;
  request_url: string | null;
  http_method: string | null;
  request_context: Record<string, unknown> | null;
  trace_id: string | null;
  user_identifier: string | null;
  release: string | null;
  tags: Record<string, unknown>;
  occurred_at: string;
}

export interface ErrorGroupItem {
  id: string;
  project_id: string;
  fingerprint: string;
  title: string;
  exception_type: string;
  culprit: string | null;
  level: ErrorLevel;
  status: ErrorGroupStatus;
  assigned_to: string | null;
  event_count: number;
  first_seen: string;
  last_seen: string;
}

export interface ErrorOverview {
  total_groups: number;
  unresolved_count: number;
  resolved_count: number;
  ignored_count: number;
  total_events: number;
  events_last_24h: number;
  top_groups: ErrorGroupItem[];
}

export interface PaginatedErrorGroups {
  items: ErrorGroupItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface PaginatedErrorEvents {
  items: ErrorEventItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface ErrorGroupDetail {
  group: ErrorGroupItem;
  latest_event: ErrorEventItem | null;
}

export const errorsApi = {
  async getOverview(projectId: string): Promise<ErrorOverview> {
    const { data } = await apiClient.get<ErrorOverview>(
      `/api/v1/projects/${projectId}/errors/overview`
    );
    return data;
  },
  async listGroups(
    projectId: string,
    params: {
      status?: string;
      level?: string;
      environment?: string;
      q?: string;
      sort?: string;
      page?: number;
      page_size?: number;
    }
  ): Promise<PaginatedErrorGroups> {
    const { data } = await apiClient.get<PaginatedErrorGroups>(
      `/api/v1/projects/${projectId}/errors`,
      { params }
    );
    return data;
  },
  async getGroupDetail(projectId: string, groupId: string): Promise<ErrorGroupDetail> {
    const { data } = await apiClient.get<ErrorGroupDetail>(
      `/api/v1/projects/${projectId}/errors/${groupId}`
    );
    return data;
  },
  async listGroupEvents(
    projectId: string,
    groupId: string,
    page = 1,
    pageSize = 10
  ): Promise<PaginatedErrorEvents> {
    const { data } = await apiClient.get<PaginatedErrorEvents>(
      `/api/v1/projects/${projectId}/errors/${groupId}/events`,
      { params: { page, page_size: pageSize } }
    );
    return data;
  },
  async updateStatus(
    projectId: string,
    groupId: string,
    status: ErrorGroupStatus
  ): Promise<ErrorGroupItem> {
    const { data } = await apiClient.patch<ErrorGroupItem>(
      `/api/v1/projects/${projectId}/errors/${groupId}`,
      { status }
    );
    return data;
  },
};
