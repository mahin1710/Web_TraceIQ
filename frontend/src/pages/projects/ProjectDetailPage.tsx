import React, { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Archive,
  Check,
  Code2,
  Copy,
  KeyRound,
  Loader2,
  Plus,
  RefreshCw,
  ShieldAlert,
  Trash2,
} from "lucide-react";
import { useNavigate, useParams } from "react-router-dom";

import { getApiErrorMessage } from "@/api/auth";
import { PlatformType, projectsApi } from "@/api/projects";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useOrg } from "@/context/OrgContext";

type TabKey = "overview" | "environments" | "keys" | "integration";

export function ProjectDetailPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { activeOrg } = useOrg();

  const [tab, setTab] = useState<TabKey>("overview");
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [description, setDescription] = useState("");
  const [platform, setPlatform] = useState<PlatformType>("python");
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const [newEnvName, setNewEnvName] = useState("");
  const [newKeyName, setNewKeyName] = useState("");
  const [newKeyEnvId, setNewKeyEnvId] = useState("");
  const [revealedKey, setRevealedKey] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const canManage = activeOrg?.my_role === "owner" || activeOrg?.my_role === "admin";

  const projectQuery = useQuery({
    queryKey: ["project", projectId],
    queryFn: () => projectsApi.get(projectId!),
    enabled: Boolean(projectId),
  });

  const keysQuery = useQuery({
    queryKey: ["project-keys", projectId],
    queryFn: () => projectsApi.listApiKeys(projectId!),
    enabled: Boolean(projectId),
  });

  const guideQuery = useQuery({
    queryKey: ["project-integration", projectId],
    queryFn: () => projectsApi.getIntegrationGuide(projectId!),
    enabled: Boolean(projectId),
  });

  useEffect(() => {
    if (projectQuery.data) {
      setName(projectQuery.data.name);
      setSlug(projectQuery.data.slug);
      setDescription(projectQuery.data.description || "");
      setPlatform(projectQuery.data.platform);
      if (!newKeyEnvId && projectQuery.data.environments.length > 0) {
        const prod = projectQuery.data.environments.find((e) => e.name === "production");
        setNewKeyEnvId((prod || projectQuery.data.environments[0]).id);
      }
    }
  }, [projectQuery.data, newKeyEnvId]);

  const invalidateProject = async () => {
    await queryClient.invalidateQueries({ queryKey: ["project", projectId] });
    await queryClient.invalidateQueries({ queryKey: ["project-keys", projectId] });
    await queryClient.invalidateQueries({ queryKey: ["project-integration", projectId] });
    await queryClient.invalidateQueries({ queryKey: ["org-projects"] });
  };

  const updateMutation = useMutation({
    mutationFn: () => projectsApi.update(projectId!, { name, slug, description, platform }),
    onSuccess: async () => {
      setErr(null);
      setMsg("Project updated.");
      await invalidateProject();
    },
    onError: (e) => {
      setMsg(null);
      setErr(getApiErrorMessage(e, "Failed to update project."));
    },
  });

  const archiveMutation = useMutation({
    mutationFn: () =>
      projectQuery.data?.status === "archived"
        ? projectsApi.unarchive(projectId!)
        : projectsApi.archive(projectId!),
    onSuccess: invalidateProject,
  });

  const deleteMutation = useMutation({
    mutationFn: () => projectsApi.remove(projectId!),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["org-projects"] });
      navigate("/projects", { replace: true });
    },
  });

  const createEnvMutation = useMutation({
    mutationFn: () => projectsApi.createEnvironment(projectId!, { name: newEnvName }),
    onSuccess: async () => {
      setErr(null);
      setNewEnvName("");
      await invalidateProject();
    },
    onError: (e) => setErr(getApiErrorMessage(e, "Failed to create environment.")),
  });

  const deleteEnvMutation = useMutation({
    mutationFn: (envId: string) => projectsApi.deleteEnvironment(projectId!, envId),
    onSuccess: invalidateProject,
    onError: (e) => setErr(getApiErrorMessage(e, "Failed to delete environment.")),
  });

  const createKeyMutation = useMutation({
    mutationFn: () =>
      projectsApi.createApiKey(projectId!, { name: newKeyName, environment_id: newKeyEnvId }),
    onSuccess: async (res) => {
      setErr(null);
      setNewKeyName("");
      setRevealedKey(res.raw_key);
      await invalidateProject();
    },
    onError: (e) => setErr(getApiErrorMessage(e, "Failed to generate API key.")),
  });

  const rotateKeyMutation = useMutation({
    mutationFn: (keyId: string) => projectsApi.rotateApiKey(projectId!, keyId),
    onSuccess: async (res) => {
      setErr(null);
      setRevealedKey(res.raw_key);
      await invalidateProject();
    },
    onError: (e) => setErr(getApiErrorMessage(e, "Failed to rotate API key.")),
  });

  const revokeKeyMutation = useMutation({
    mutationFn: (keyId: string) => projectsApi.revokeApiKey(projectId!, keyId),
    onSuccess: invalidateProject,
  });

  const copyText = async (value: string) => {
    await navigator.clipboard.writeText(value);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  if (projectQuery.isLoading) {
    return (
      <div className="flex items-center gap-2 text-sm text-muted-foreground">
        <Loader2 className="h-4 w-4 animate-spin" />
        <span>Loading project...</span>
      </div>
    );
  }

  if (projectQuery.isError || !projectQuery.data) {
    return (
      <Card>
        <CardContent className="py-6 text-sm text-destructive">
          Project not found or you do not have access.
        </CardContent>
      </Card>
    );
  }

  const project = projectQuery.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight">{project.name}</h1>
            <Badge variant="outline">{project.platform}</Badge>
            <Badge variant={project.status === "active" ? "success" : "secondary"}>
              {project.status}
            </Badge>
          </div>
          <p className="text-xs text-muted-foreground">
            Identifier: <code className="font-mono">{project.slug}</code> · Created{" "}
            {new Date(project.created_at).toLocaleDateString()}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {(["overview", "environments", "keys", "integration"] as TabKey[]).map((t) => (
            <Button
              key={t}
              variant={tab === t ? "default" : "outline"}
              size="sm"
              onClick={() => setTab(t)}
              className="capitalize"
            >
              {t === "keys" ? "API Keys" : t === "integration" ? "SDK Integration" : t}
            </Button>
          ))}
        </div>
      </div>

      {err && (
        <div className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {err}
        </div>
      )}
      {msg && (
        <div className="rounded-md border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-700 dark:text-emerald-300">
          {msg}
        </div>
      )}

      {revealedKey && (
        <Card className="border-amber-500/50 bg-amber-500/10">
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2 text-sm text-amber-800 dark:text-amber-200">
              <ShieldAlert className="h-4 w-4" />
              Copy Your API Key Now — It Will Never Be Shown Again
            </CardTitle>
          </CardHeader>
          <CardContent className="flex flex-wrap items-center justify-between gap-3">
            <code className="rounded bg-background px-3 py-1.5 font-mono text-xs border">
              {revealedKey}
            </code>
            <div className="flex gap-2">
              <Button size="sm" variant="outline" onClick={() => copyText(revealedKey)}>
                {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                <span>{copied ? "Copied" : "Copy Key"}</span>
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setRevealedKey(null)}>
                Dismiss
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {tab === "overview" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Project Configuration</CardTitle>
            </CardHeader>
            <CardContent>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  updateMutation.mutate();
                }}
                className="space-y-4"
              >
                <div className="space-y-1.5">
                  <Label htmlFor="editName">Project Name</Label>
                  <Input
                    id="editName"
                    disabled={!canManage}
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="editSlug">Identifier</Label>
                  <Input
                    id="editSlug"
                    disabled={!canManage}
                    value={slug}
                    onChange={(e) => setSlug(e.target.value)}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="editPlatform">Platform</Label>
                  <select
                    id="editPlatform"
                    disabled={!canManage}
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
                  <Label htmlFor="editDesc">Description</Label>
                  <Input
                    id="editDesc"
                    disabled={!canManage}
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                  />
                </div>
                {canManage && (
                  <Button type="submit" disabled={updateMutation.isPending}>
                    Save Changes
                  </Button>
                )}
              </form>
            </CardContent>
          </Card>

          {canManage && (
            <Card>
              <CardHeader>
                <CardTitle>Lifecycle Actions</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex items-center justify-between gap-4 rounded-md border p-4">
                  <div>
                    <p className="font-medium text-sm">
                      {project.status === "archived" ? "Unarchive Project" : "Archive Project"}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      Archived projects are hidden from default listings without deleting data.
                    </p>
                  </div>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => archiveMutation.mutate()}
                    disabled={archiveMutation.isPending}
                  >
                    <Archive className="h-4 w-4" />
                    <span>{project.status === "archived" ? "Restore" : "Archive"}</span>
                  </Button>
                </div>

                <div className="flex items-center justify-between gap-4 rounded-md border border-destructive/40 p-4">
                  <div>
                    <p className="font-medium text-sm text-destructive">Delete Project</p>
                    <p className="text-xs text-muted-foreground">
                      Permanently deletes this project, its environments, and all API keys.
                    </p>
                  </div>
                  <Button
                    variant="destructive"
                    size="sm"
                    onClick={() => deleteMutation.mutate()}
                    disabled={deleteMutation.isPending}
                  >
                    <Trash2 className="h-4 w-4" />
                    <span>Delete</span>
                  </Button>
                </div>
              </CardContent>
            </Card>
          )}
        </div>
      )}

      {tab === "environments" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Environments</CardTitle>
            </CardHeader>
            <CardContent className="divide-y">
              {project.environments.map((env) => (
                <div key={env.id} className="flex items-center justify-between py-3">
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-sm">{env.name}</span>
                    {env.is_default && <Badge variant="secondary">Default</Badge>}
                  </div>
                  {canManage && project.environments.length > 1 && (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => deleteEnvMutation.mutate(env.id)}
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  )}
                </div>
              ))}
            </CardContent>
          </Card>

          {canManage && (
            <Card>
              <CardHeader>
                <CardTitle>Add Environment</CardTitle>
              </CardHeader>
              <CardContent>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    createEnvMutation.mutate();
                  }}
                  className="space-y-4"
                >
                  <div className="space-y-1.5">
                    <Label htmlFor="envName">Environment Name</Label>
                    <Input
                      id="envName"
                      required
                      placeholder="qa-sandbox"
                      value={newEnvName}
                      onChange={(e) => setNewEnvName(e.target.value)}
                    />
                  </div>
                  <Button type="submit" disabled={createEnvMutation.isPending}>
                    <Plus className="h-4 w-4" />
                    <span>Create Environment</span>
                  </Button>
                </form>
              </CardContent>
            </Card>
          )}
        </div>
      )}

      {tab === "keys" && (
        <div className="space-y-6">
          {canManage && (
            <Card>
              <CardHeader>
                <CardTitle>Generate API Key</CardTitle>
              </CardHeader>
              <CardContent>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    createKeyMutation.mutate();
                  }}
                  className="flex flex-wrap items-end gap-4"
                >
                  <div className="flex-1 min-w-[200px] space-y-1.5">
                    <Label htmlFor="keyName">Key Label</Label>
                    <Input
                      id="keyName"
                      required
                      placeholder="Production Backend"
                      value={newKeyName}
                      onChange={(e) => setNewKeyName(e.target.value)}
                    />
                  </div>
                  <div className="w-48 space-y-1.5">
                    <Label htmlFor="keyEnv">Environment</Label>
                    <select
                      id="keyEnv"
                      className="flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm"
                      value={newKeyEnvId}
                      onChange={(e) => setNewKeyEnvId(e.target.value)}
                    >
                      {project.environments.map((env) => (
                        <option key={env.id} value={env.id}>
                          {env.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <Button type="submit" disabled={createKeyMutation.isPending}>
                    <KeyRound className="h-4 w-4" />
                    <span>Generate Key</span>
                  </Button>
                </form>
              </CardContent>
            </Card>
          )}

          <Card>
            <CardHeader>
              <CardTitle>API Keys</CardTitle>
            </CardHeader>
            <CardContent>
              {!keysQuery.data?.length ? (
                <p className="text-sm text-muted-foreground">No API keys generated yet.</p>
              ) : (
                <div className="divide-y">
                  {keysQuery.data.map((k) => (
                    <div
                      key={k.id}
                      className="flex flex-wrap items-center justify-between gap-3 py-3"
                    >
                      <div className="space-y-0.5">
                        <div className="flex items-center gap-2 text-sm font-medium">
                          <span>{k.name}</span>
                          <Badge variant="outline">{k.environment_name}</Badge>
                          <Badge variant={k.is_active ? "success" : "destructive"}>
                            {k.is_active ? "Active" : "Revoked"}
                          </Badge>
                        </div>
                        <p className="text-xs text-muted-foreground">
                          Prefix: <code className="font-mono">{k.key_prefix}...</code> · Created{" "}
                          {new Date(k.created_at).toLocaleString()}
                        </p>
                      </div>

                      {canManage && k.is_active && (
                        <div className="flex gap-2">
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => rotateKeyMutation.mutate(k.id)}
                          >
                            <RefreshCw className="h-3.5 w-3.5" />
                            <span>Rotate</span>
                          </Button>
                          <Button
                            variant="destructive"
                            size="sm"
                            onClick={() => revokeKeyMutation.mutate(k.id)}
                          >
                            <span>Revoke</span>
                          </Button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {tab === "integration" && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0">
            <CardTitle className="flex items-center gap-2">
              <Code2 className="h-5 w-5 text-primary" />
              <span>SDK Integration Guide ({guideQuery.data?.platform ?? project.platform})</span>
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            {guideQuery.data && (
              <>
                <div className="space-y-1">
                  <Label>1. Install SDK</Label>
                  <pre className="rounded-md bg-slate-950 p-3 text-xs text-slate-100 overflow-x-auto">
                    {guideQuery.data.install_command}
                  </pre>
                </div>

                <div className="space-y-1">
                  <Label>2. Initialize Client with Your Project API Key</Label>
                  <pre className="rounded-md bg-slate-950 p-4 text-xs text-slate-100 overflow-x-auto">
                    {guideQuery.data.code_snippet}
                  </pre>
                </div>

                <div className="text-xs text-muted-foreground">
                  Ingestion Endpoint:{" "}
                  <code className="font-mono text-foreground">
                    {guideQuery.data.ingest_endpoint}
                  </code>
                </div>
              </>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
