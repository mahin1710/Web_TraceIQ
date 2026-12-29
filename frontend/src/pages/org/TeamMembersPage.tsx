import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, Trash2 } from "lucide-react";

import { getApiErrorMessage } from "@/api/auth";
import { orgApi } from "@/api/organizations";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/context/AuthContext";
import { useOrg } from "@/context/OrgContext";

export function TeamMembersPage() {
  const { activeOrg, refreshOrgs } = useOrg();
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [error, setError] = useState<string | null>(null);

  const canManage = activeOrg?.my_role === "owner" || activeOrg?.my_role === "admin";

  const membersQuery = useQuery({
    queryKey: ["org-members", activeOrg?.id],
    queryFn: () => orgApi.listMembers(activeOrg!.id),
    enabled: Boolean(activeOrg?.id),
  });

  const removeMutation = useMutation({
    mutationFn: (memberId: string) => orgApi.removeMember(activeOrg!.id, memberId),
    onSuccess: async () => {
      setError(null);
      await queryClient.invalidateQueries({ queryKey: ["org-members", activeOrg?.id] });
      await refreshOrgs();
    },
    onError: (e) => setError(getApiErrorMessage(e, "Failed to remove member.")),
  });

  if (!activeOrg) {
    return (
      <Card>
        <CardContent className="py-6 text-sm text-muted-foreground">
          Create or select an organization to view team members.
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Team Members</h1>
        <p className="text-sm text-muted-foreground">
          Active members in <span className="font-medium text-foreground">{activeOrg.name}</span>.
        </p>
      </div>

      {error && (
        <div className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {error}
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Members ({membersQuery.data?.length ?? 0})</CardTitle>
        </CardHeader>
        <CardContent>
          {membersQuery.isLoading ? (
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" />
              <span>Loading members...</span>
            </div>
          ) : !membersQuery.data?.length ? (
            <p className="text-sm text-muted-foreground">No members found.</p>
          ) : (
            <div className="divide-y">
              {membersQuery.data.map((member) => (
                <div
                  key={member.id}
                  className="flex flex-wrap items-center justify-between gap-3 py-3"
                >
                  <div>
                    <div className="flex items-center gap-2 font-medium">
                      <span>{member.full_name}</span>
                      {member.user_id === user?.id && <Badge variant="secondary">You</Badge>}
                      <Badge variant="outline" className="uppercase">
                        {member.role}
                      </Badge>
                    </div>
                    <p className="text-xs text-muted-foreground">
                      {member.email} · Joined {new Date(member.joined_at).toLocaleDateString()}
                    </p>
                  </div>

                  {canManage && member.user_id !== user?.id && (
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={removeMutation.isPending}
                      onClick={() => removeMutation.mutate(member.id)}
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      <span>Remove</span>
                    </Button>
                  )}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
