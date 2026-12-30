import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, FolderKanban, KeyRound, Loader2, Plus } from "lucide-react";
import { Link } from "react-router-dom";

import { getApiErrorMessage } from "@/api/auth";
import { PlatformType, projectsApi } from "@/api/projects";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useOrg } from "@/context/OrgContext";

const PLATFORM_LABELS: Record<PlatformType, string> = {
  python: "Python",
  fastapi: "FastAPI",
  django: "Django",
  generic_http: "Generic HTTP",
};

export function ProjectsPage() {
  const { activeOrg } = useOrg();
  const queryClient = useQueryClient();

  const [includeArchived, setIncludeArchived] = useState(false);
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [description, setDescription] = useState("");
  const [platform, setPlatform] = useState<PlatformType>("fastapi");
  const [err, setErr] = useState<string | null>(null);

  const canManage = activeOrg?.my_role === "owner" || activeOrg?.my_role === "admin";

  const projectsQuery = useQuery({
    queryKey: ["org-projects", activeOrg?.id, includeArchived],
    queryFn: () => projectsApi.list(activeOrg!.id, includeArchived),
    enabled: Boolean(activeOrg?.id),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      projectsApi.create(activeOrg!.id, {
        name,
        slug: slug.trim() || undefined,
        description: description.trim() || undefined,
        platform,
      }),
    onSuccess: async () => {
      setErr(null);
      setName("");
      setSlug("");
      setDescription("");
      await queryClient.invalidateQueries({ queryKey: ["org-projects", activeOrg?.id] });
    },
    onError: (e) => setErr(getApiErrorMessage(e, "Failed to create project.")),
  });

  if (!activeOrg) {
    return (
      <Card>
        <CardContent className="py-6 text-sm text-muted-foreground">
          Create or select an organization first to manage projects.
        </CardContent>
      </Card>
    );
  }

  const handleCreate = (e: React.FormEvent) => {
    e.preventDefault();
    createMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Projects</h1>
          <p className="text-sm text-muted-foreground">
            Manage monitored applications, environments, and API keys for {activeOrg.name}.
          </p>
        </div>
        <label className="flex items-center gap-2 text-sm text-muted-foreground">
          <input
            type="checkbox"
            checked={includeArchived}
            onChange={(e) => setIncludeArchived(e.target.checked)}
          />
          Show archived
        </label>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Monitored Projects ({projectsQuery.data?.length ?? 0})</CardTitle>
          </CardHeader>
          <CardContent>
            {projectsQuery.isLoading ? (
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>Loading projects...</span>
              </div>
            ) : !projectsQuery.data?.length ? (
              <p className="text-sm text-muted-foreground">
                No projects yet. Create your first project to generate an ingestion API key.
              </p>
            ) : (
              <div className="divide-y">
                {projectsQuery.data.map((proj) => (
                  <div
                    key={proj.id}
                    className="flex flex-wrap items-center justify-between gap-4 py-3.5"
                  >
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <FolderKanban className="h-4 w-4 text-primary" />
                        <Link
                          to={`/projects/${proj.id}`}
                          className="font-semibold hover:underline"
                        >
                          {proj.name}
                        </Link>
                        <Badge variant="outline">{PLATFORM_LABELS[proj.platform]}</Badge>
                        {proj.status === "archived" && (
                          <Badge variant="secondary">Archived</Badge>
                        )}
                      </div>
                      <p className="text-xs text-muted-foreground">
                        ID: <code className="font-mono">{proj.slug}</code> ·{" "}
                        {proj.environments.length} envs ·{" "}
                        <span className="inline-flex items-center gap-1">
                          <KeyRound className="h-3 w-3" /> {proj.active_key_count} active key(s)
                        </span>
                      </p>
                    </div>
                    <Button variant="outline" size="sm" asChild>
                      <Link to={`/projects/${proj.id}`}>
                        <span>Manage</span>
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Link>
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>New Project</CardTitle>
          </CardHeader>
          <CardContent>
            {!canManage ? (
              <p className="text-sm text-muted-foreground">
                Only Organization Owners and Admins can create projects.
              </p>
            ) : (
              <form onSubmit={handleCreate} className="space-y-4">
                {err && (
                  <div className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                    {err}
                  </div>
                )}

                <div className="space-y-1.5">
                  <Label htmlFor="projName">Project Name</Label>
                  <Input
                    id="projName"
                    required
                    minLength={2}
                    placeholder="Payments API"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="projSlug">Identifier (optional)</Label>
                  <Input
                    id="projSlug"
                    placeholder="payments-api"
                    value={slug}
                    onChange={(e) => setSlug(e.target.value)}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="projPlatform">Platform</Label>
                  <select
                    id="projPlatform"
                    className="flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm"
                    value={platform}
                    onChange={(e) => setPlatform(e.target.value as PlatformType)}
                  >
                    <option value="python">Python</option>
                    <option value="fastapi">FastAPI</option>
                    <option value="django">Django</option>
                    <option value="generic_http">Generic HTTP Application</option>
                  </select>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="projDesc">Description (optional)</Label>
                  <Input
                    id="projDesc"
                    placeholder="Checkout & billing service"
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                  />
                </div>

                <Button type="submit" className="w-full" disabled={createMutation.isPending}>
                  {createMutation.isPending ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Plus className="h-4 w-4" />
                  )}
                  <span>Create Project</span>
                </Button>
              </form>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
