import React, { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Building2, Loader2, Plus, Users } from "lucide-react";

import { getApiErrorMessage } from "@/api/auth";
import { orgApi } from "@/api/organizations";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useOrg } from "@/context/OrgContext";

export function OrgOverviewPage() {
  const { activeOrg, organizations, setActiveOrgId, refreshOrgs } = useOrg();
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [description, setDescription] = useState("");
  const [err, setErr] = useState<string | null>(null);

  const activitiesQuery = useQuery({
    queryKey: ["org-activities", activeOrg?.id],
    queryFn: () => orgApi.listActivities(activeOrg!.id),
    enabled: Boolean(activeOrg?.id),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      orgApi.createOrg({
        name,
        slug: slug.trim() || undefined,
        description: description.trim() || undefined,
      }),
    onSuccess: async (created) => {
      setErr(null);
      setName("");
      setSlug("");
      setDescription("");
      await refreshOrgs();
      setActiveOrgId(created.id);
    },
    onError: (e) => {
      setErr(getApiErrorMessage(e, "Failed to create organization."));
    },
  });

  const handleCreate = (e: React.FormEvent) => {
    e.preventDefault();
    createMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Organization Overview</h1>
        <p className="text-sm text-muted-foreground">
          Create isolated tenant organizations, switch workspaces, and review team activity.
        </p>
      </div>

      {activeOrg ? (
        <div className="grid gap-4 md:grid-cols-3">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">Active Organization</CardTitle>
              <Building2 className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-xl font-bold">{activeOrg.name}</div>
              <p className="text-xs text-muted-foreground">Slug: {activeOrg.slug}</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">Your Role</CardTitle>
              <Badge variant="default" className="uppercase">
                {activeOrg.my_role}
              </Badge>
            </CardHeader>
            <CardContent>
              <div className="text-xl font-bold capitalize">{activeOrg.my_role}</div>
              <p className="text-xs text-muted-foreground">Plan: {activeOrg.plan}</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">Team Members</CardTitle>
              <Users className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-xl font-bold">{activeOrg.member_count}</div>
              <p className="text-xs text-muted-foreground">
                Total workspaces: {organizations.length}
              </p>
            </CardContent>
          </Card>
        </div>
      ) : (
        <Card>
          <CardContent className="py-6 text-sm text-muted-foreground">
            You do not belong to any organization yet. Create your first organization below.
          </CardContent>
        </Card>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Create Organization</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleCreate} className="space-y-4">
              {err && (
                <div className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                  {err}
                </div>
              )}

              <div className="space-y-1.5">
                <Label htmlFor="orgName">Organization Name</Label>
                <Input
                  id="orgName"
                  required
                  minLength={2}
                  placeholder="Acme Engineering"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="orgSlug">Slug (optional)</Label>
                <Input
                  id="orgSlug"
                  placeholder="acme-engineering"
                  value={slug}
                  onChange={(e) => setSlug(e.target.value)}
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="orgDesc">Description (optional)</Label>
                <Input
                  id="orgDesc"
                  placeholder="Core platform observability workspace"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                />
              </div>

              <Button type="submit" disabled={createMutation.isPending}>
                {createMutation.isPending ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Plus className="h-4 w-4" />
                )}
                <span>Create Organization</span>
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Team Activity Feed</CardTitle>
          </CardHeader>
          <CardContent>
            {!activeOrg ? (
              <p className="text-sm text-muted-foreground">Select or create an organization.</p>
            ) : activitiesQuery.isLoading ? (
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>Loading activity...</span>
              </div>
            ) : !activitiesQuery.data?.length ? (
              <p className="text-sm text-muted-foreground">No recorded activity yet.</p>
            ) : (
              <div className="max-h-80 space-y-3 overflow-y-auto pr-1">
                {activitiesQuery.data.map((act) => (
                  <div key={act.id} className="rounded-md border p-3 text-sm">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium">{act.action}</span>
                      <span className="text-xs text-muted-foreground">
                        {new Date(act.created_at).toLocaleString()}
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-muted-foreground">
                      Actor: {act.actor_name || act.actor_email || "System"}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
