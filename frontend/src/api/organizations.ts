import { apiClient } from "@/api/client";

export type OrgRole = "owner" | "admin" | "developer" | "viewer";

export interface Organization {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  billing_email: string | null;
  plan: string;
  my_role: OrgRole;
  member_count: number;
  created_at: string;
  updated_at: string;
}

export interface OrgMember {
  id: string;
  user_id: string;
  email: string;
  full_name: string;
  job_title: string | null;
  role: OrgRole;
  joined_at: string;
}

export interface OrgInvitation {
  id: string;
  organization_id: string;
  email: string;
  role: OrgRole;
  status: "pending" | "accepted" | "revoked" | "expired";
  invited_by_email: string | null;
  expires_at: string;
  created_at: string;
}

export interface TeamActivity {
  id: string;
  action: string;
  target_type: string;
  target_id: string | null;
  actor_email: string | null;
  actor_name: string | null;
  details: Record<string, unknown>;
  created_at: string;
}

export const orgApi = {
  async listOrgs(): Promise<Organization[]> {
    const { data } = await apiClient.get<Organization[]>("/api/v1/orgs");
    return data;
  },
  async createOrg(payload: {
    name: string;
    slug?: string;
    description?: string;
    billing_email?: string;
  }): Promise<Organization> {
    const { data } = await apiClient.post<Organization>("/api/v1/orgs", payload);
    return data;
  },
  async updateOrg(
    orgId: string,
    payload: { name?: string; slug?: string; description?: string; billing_email?: string }
  ): Promise<Organization> {
    const { data } = await apiClient.patch<Organization>(`/api/v1/orgs/${orgId}`, payload);
    return data;
  },
  async deleteOrg(orgId: string): Promise<{ message: string }> {
    const { data } = await apiClient.delete<{ message: string }>(`/api/v1/orgs/${orgId}`);
    return data;
  },
  async listMembers(orgId: string): Promise<OrgMember[]> {
    const { data } = await apiClient.get<OrgMember[]>(`/api/v1/orgs/${orgId}/members`);
    return data;
  },
  async updateMemberRole(orgId: string, memberId: string, role: OrgRole): Promise<OrgMember> {
    const { data } = await apiClient.patch<OrgMember>(
      `/api/v1/orgs/${orgId}/members/${memberId}`,
      { role }
    );
    return data;
  },
  async removeMember(orgId: string, memberId: string): Promise<{ message: string }> {
    const { data } = await apiClient.delete<{ message: string }>(
      `/api/v1/orgs/${orgId}/members/${memberId}`
    );
    return data;
  },
  async listInvitations(orgId: string): Promise<OrgInvitation[]> {
    const { data } = await apiClient.get<OrgInvitation[]>(`/api/v1/orgs/${orgId}/invitations`);
    return data;
  },
  async createInvitation(
    orgId: string,
    payload: { email: string; role: OrgRole; expires_in_days: number }
  ): Promise<OrgInvitation> {
    const { data } = await apiClient.post<OrgInvitation>(
      `/api/v1/orgs/${orgId}/invitations`,
      payload
    );
    return data;
  },
  async revokeInvitation(orgId: string, invitationId: string): Promise<{ message: string }> {
    const { data } = await apiClient.delete<{ message: string }>(
      `/api/v1/orgs/${orgId}/invitations/${invitationId}`
    );
    return data;
  },
  async acceptInvitation(token: string): Promise<Organization> {
    const { data } = await apiClient.post<Organization>("/api/v1/orgs/invitations/accept", {
      token,
    });
    return data;
  },
  async listActivities(orgId: string): Promise<TeamActivity[]> {
    const { data } = await apiClient.get<TeamActivity[]>(`/api/v1/orgs/${orgId}/activities`);
    return data;
  },
};
