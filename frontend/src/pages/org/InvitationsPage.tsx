import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, MailPlus, XCircle } from "lucide-react";

import { getApiErrorMessage } from "@/api/auth";
import { orgApi, OrgRole } from "@/api/organizations";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useOrg } from "@/context/OrgContext";

export function InvitationsPage() {
  const { activeOrg, refreshOrgs, setActiveOrgId } = useOrg();
  const queryClient = useQueryClient();

  const [email, setEmail] = useState("");
  const [role, setRole] = useState<OrgRole>("developer");
  const [expiresDays, setExpiresDays] = useState(7);
  const [inviteMsg, setInviteMsg] = useState<string | null>(null);
  const [inviteErr, setInviteErr] = useState<string | null>(null);

  const [acceptToken, setAcceptToken] = useState("");
  const [acceptMsg, setAcceptMsg] = useState<string | null>(null);
  const [acceptErr, setAcceptErr] = useState<string | null>(null);

  const canInvite = activeOrg?.my_role === "owner" || activeOrg?.my_role === "admin";

  const invitationsQuery = useQuery({
    queryKey: ["org-invitations", activeOrg?.id],
    queryFn: () => orgApi.listInvitations(activeOrg!.id),
    enabled: Boolean(activeOrg?.id),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      orgApi.createInvitation(activeOrg!.id, {
        email,
        role,
        expires_in_days: expiresDays,
      }),
    onSuccess: async () => {
      setInviteErr(null);
      setInviteMsg(`Invitation sent to ${email}.`);
      setEmail("");
      await queryClient.invalidateQueries({ queryKey: ["org-invitations", activeOrg?.id] });
    },
    onError: (e) => {
      setInviteMsg(null);
      setInviteErr(getApiErrorMessage(e, "Failed to send invitation."));
    },
  });

  const revokeMutation = useMutation({
    mutationFn: (invitationId: string) => orgApi.revokeInvitation(activeOrg!.id, invitationId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["org-invitations", activeOrg?.id] });
    },
  });

  const acceptMutation = useMutation({
    mutationFn: () => orgApi.acceptInvitation(acceptToken),
    onSuccess: async (org) => {
      setAcceptErr(null);
      setAcceptMsg(`Joined ${org.name} as ${org.my_role}.`);
      setAcceptToken("");
      await refreshOrgs();
      setActiveOrgId(org.id);
    },
    onError: (e) => {
      setAcceptMsg(null);
      setAcceptErr(getApiErrorMessage(e, "Failed to accept invitation."));
    },
  });

  const handleInvite = (e: React.FormEvent) => {
    e.preventDefault();
    createMutation.mutate();
  };

  const handleAccept = (e: React.FormEvent) => {
    e.preventDefault();
    acceptMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Team Invitations</h1>
        <p className="text-sm text-muted-foreground">
          Invite teammates with role-scoped access and expiration windows, or accept an invitation token.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Send Invitation</CardTitle>
          </CardHeader>
          <CardContent>
            {!activeOrg ? (
              <p className="text-sm text-muted-foreground">Select an organization first.</p>
            ) : !canInvite ? (
              <p className="text-sm text-muted-foreground">
                Only Organization Owners and Admins can send invitations.
              </p>
            ) : (
              <form onSubmit={handleInvite} className="space-y-4">
                {inviteErr && (
                  <div className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                    {inviteErr}
                  </div>
                )}
                {inviteMsg && (
                  <div className="rounded-md border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-700 dark:text-emerald-300">
                    {inviteMsg}
                  </div>
                )}

                <div className="space-y-1.5">
                  <Label htmlFor="inviteEmail">Teammate Email</Label>
                  <Input
                    id="inviteEmail"
                    type="email"
                    required
                    placeholder="teammate@company.com"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                  />
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    <Label htmlFor="inviteRole">Role</Label>
                    <select
                      id="inviteRole"
                      className="flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm"
                      value={role}
                      onChange={(e) => setRole(e.target.value as OrgRole)}
                    >
                      <option value="viewer">Viewer</option>
                      <option value="developer">Developer</option>
                      <option value="admin">Admin</option>
                      {activeOrg.my_role === "owner" && <option value="owner">Owner</option>}
                    </select>
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="inviteExpires">Expires (Days)</Label>
                    <Input
                      id="inviteExpires"
                      type="number"
                      min={1}
                      max={30}
                      value={expiresDays}
                      onChange={(e) => setExpiresDays(Number(e.target.value) || 7)}
                    />
                  </div>
                </div>

                <Button type="submit" disabled={createMutation.isPending}>
                  {createMutation.isPending ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <MailPlus className="h-4 w-4" />
                  )}
                  <span>Send Invitation</span>
                </Button>
              </form>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Accept Invitation Token</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleAccept} className="space-y-4">
              {acceptErr && (
                <div className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                  {acceptErr}
                </div>
              )}
              {acceptMsg && (
                <div className="rounded-md border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-700 dark:text-emerald-300">
                  {acceptMsg}
                </div>
              )}

              <div className="space-y-1.5">
                <Label htmlFor="acceptToken">Invitation Token</Label>
                <Input
                  id="acceptToken"
                  required
                  placeholder="Paste invitation token"
                  value={acceptToken}
                  onChange={(e) => setAcceptToken(e.target.value)}
                />
              </div>

              <Button type="submit" variant="outline" disabled={acceptMutation.isPending}>
                {acceptMutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
                <span>Join Organization</span>
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>

      {activeOrg && (
        <Card>
          <CardHeader>
            <CardTitle>Invitation History</CardTitle>
          </CardHeader>
          <CardContent>
            {invitationsQuery.isLoading ? (
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>Loading invitations...</span>
              </div>
            ) : !invitationsQuery.data?.length ? (
              <p className="text-sm text-muted-foreground">No invitations yet.</p>
            ) : (
              <div className="divide-y">
                {invitationsQuery.data.map((inv) => (
                  <div
                    key={inv.id}
                    className="flex flex-wrap items-center justify-between gap-3 py-3"
                  >
                    <div>
                      <div className="flex items-center gap-2 text-sm font-medium">
                        <span>{inv.email}</span>
                        <Badge variant="outline" className="uppercase">
                          {inv.role}
                        </Badge>
                        <Badge
                          variant={
                            inv.status === "accepted"
                              ? "success"
                              : inv.status === "pending"
                                ? "warning"
                                : "destructive"
                          }
                        >
                          {inv.status}
                        </Badge>
                      </div>
                      <p className="text-xs text-muted-foreground">
                        Expires {new Date(inv.expires_at).toLocaleString()}
                      </p>
                    </div>

                    {canInvite && inv.status === "pending" && (
                      <Button
                        variant="ghost"
                        size="sm"
                        disabled={revokeMutation.isPending}
                        onClick={() => revokeMutation.mutate(inv.id)}
                      >
                        <XCircle className="h-4 w-4" />
                        <span>Revoke</span>
                      </Button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
