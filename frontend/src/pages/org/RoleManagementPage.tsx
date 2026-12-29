import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, Shield } from "lucide-react";

import { getApiErrorMessage } from "@/api/auth";
import { orgApi, OrgRole } from "@/api/organizations";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/context/AuthContext";
import { useOrg } from "@/context/OrgContext";

const ROLE_MATRIX: Array<{ role: string; permissions: string }> = [
  {
    role: "Organization Owner",
    permissions: "Full workspace control, billing, delete org, assign/remove Owners and Admins.",
  },
  {
    role: "Organization Admin",
    permissions: "Manage org settings, invite/remove Developers & Viewers, manage projects & API keys.",
  },
  {
    role: "Developer",
    permissions: "View telemetry, resolve/ignore errors, manage alerts & incidents.",
  },
  {
    role: "Viewer",
    permissions: "Read-only access to dashboards, errors, traces, logs, and server health.",
  },
];

export function RoleManagementPage() {
  const { activeOrg, refreshOrgs } = useOrg();
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const canManageRoles = activeOrg?.my_role === "owner" || activeOrg?.my_role === "admin";

  const membersQuery = useQuery({
    queryKey: ["org-members", activeOrg?.id],
    queryFn: () => orgApi.listMembers(activeOrg!.id),
    enabled: Boolean(activeOrg?.id),
  });

  const roleMutation = useMutation({
    mutationFn: ({ memberId, role }: { memberId: string; role: OrgRole }) =>
      orgApi.updateMemberRole(activeOrg!.id, memberId, role),
    onSuccess: async (updated) => {
      setError(null);
      setSuccess(`Updated ${updated.full_name}'s role to ${updated.role}.`);
      await queryClient.invalidateQueries({ queryKey: ["org-members", activeOrg?.id] });
      await refreshOrgs();
    },
    onError: (e) => {
      setSuccess(null);
      setError(getApiErrorMessage(e, "Failed to update role."));
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Role Management</h1>
        <p className="text-sm text-muted-foreground">
          Review RBAC capabilities and assign roles within your active organization.
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {ROLE_MATRIX.map((item) => (
          <Card key={item.role}>
            <CardHeader className="flex flex-row items-center gap-2 space-y-0 pb-2">
              <Shield className="h-4 w-4 text-primary" />
              <CardTitle className="text-sm font-semibold">{item.role}</CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">{item.permissions}</CardContent>
          </Card>
        ))}
      </div>

      {activeOrg && (
        <Card>
          <CardHeader>
            <CardTitle>Assign Member Roles</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            {error && (
              <div className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {error}
              </div>
            )}
            {success && (
              <div className="rounded-md border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-700 dark:text-emerald-300">
                {success}
              </div>
            )}

            {membersQuery.isLoading ? (
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>Loading members...</span>
              </div>
            ) : !membersQuery.data?.length ? (
              <p className="text-sm text-muted-foreground">No members found.</p>
            ) : (
              <div className="divide-y">
                {membersQuery.data.map((member) => {
                  const isSelf = member.user_id === user?.id;
                  const disabled =
                    !canManageRoles ||
                    roleMutation.isPending ||
                    (activeOrg.my_role !== "owner" && member.role === "owner");

                  return (
                    <div
                      key={member.id}
                      className="flex flex-wrap items-center justify-between gap-3 py-3"
                    >
                      <div>
                        <div className="flex items-center gap-2 text-sm font-medium">
                          <span>{member.full_name}</span>
                          {isSelf && <Badge variant="secondary">You</Badge>}
                        </div>
                        <p className="text-xs text-muted-foreground">{member.email}</p>
                      </div>

                      <select
                        aria-label={`Role for ${member.email}`}
                        disabled={disabled}
                        className="h-9 rounded-md border border-input bg-background px-3 py-1 text-sm disabled:opacity-50"
                        value={member.role}
                        onChange={(e) =>
                          roleMutation.mutate({
                            memberId: member.id,
                            role: e.target.value as OrgRole,
                          })
                        }
                      >
                        <option value="viewer">Viewer</option>
                        <option value="developer">Developer</option>
                        <option value="admin">Admin</option>
                        {activeOrg.my_role === "owner" && <option value="owner">Owner</option>}
                      </select>
                    </div>
                  );
                })}
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
