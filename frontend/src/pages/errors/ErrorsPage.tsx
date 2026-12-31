import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, EyeOff, Loader2, Search } from "lucide-react";
import { Link } from "react-router-dom";

import { ErrorGroupStatus, errorsApi } from "@/api/errors";
import { projectsApi } from "@/api/projects";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useOrg } from "@/context/OrgContext";

export function ErrorsPage() {
  const { activeOrg } = useOrg();
  const queryClient = useQueryClient();

  const [selectedProjectId, setSelectedProjectId] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [levelFilter, setLevelFilter] = useState<string>("");
  const [envFilter, setEnvFilter] = useState<string>("");
  const [search, setSearch] = useState<string>("");
  const [sort, setSort] = useState<string>("last_seen");
  const [page, setPage] = useState<number>(1);
  const pageSize = 15;

  const projectsQuery = useQuery({
    queryKey: ["org-projects", activeOrg?.id, false],
    queryFn: () => projectsApi.list(activeOrg!.id, false),
    enabled: Boolean(activeOrg?.id),
  });

  useEffect(() => {
    const list = projectsQuery.data || [];
    if (list.length > 0 && !list.some((p) => p.id === selectedProjectId)) {
      setSelectedProjectId(list[0].id);
    }
  }, [projectsQuery.data, selectedProjectId]);

  const overviewQuery = useQuery({
    queryKey: ["error-overview", selectedProjectId],
    queryFn: () => errorsApi.getOverview(selectedProjectId),
    enabled: Boolean(selectedProjectId),
  });

  const groupsQuery = useQuery({
    queryKey: [
      "error-groups",
      selectedProjectId,
      statusFilter,
      levelFilter,
      envFilter,
      search,
      sort,
      page,
    ],
    queryFn: () =>
      errorsApi.listGroups(selectedProjectId, {
        status: statusFilter || undefined,
        level: levelFilter || undefined,
        environment: envFilter || undefined,
        q: search.trim() || undefined,
        sort,
        page,
        page_size: pageSize,
      }),
    enabled: Boolean(selectedProjectId),
  });

  const statusMutation = useMutation({
    mutationFn: ({ groupId, status }: { groupId: string; status: ErrorGroupStatus }) =>
      errorsApi.updateStatus(selectedProjectId, groupId, status),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["error-groups", selectedProjectId] });
      await queryClient.invalidateQueries({ queryKey: ["error-overview", selectedProjectId] });
    },
  });

  if (!activeOrg) {
    return (
      <Card>
        <CardContent className="py-6 text-sm text-muted-foreground">
          Select or create an organization to view application errors.
        </CardContent>
      </Card>
    );
  }

  const totalPages = Math.max(1, Math.ceil((groupsQuery.data?.total ?? 0) / pageSize));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Application Error Tracking</h1>
          <p className="text-sm text-muted-foreground">
            Grouped exceptions, frequency trends, and status triage.
          </p>
        </div>

        <select
          aria-label="Select Project"
          className="h-9 rounded-md border border-input bg-background px-3 py-1 text-sm"
          value={selectedProjectId}
          onChange={(e) => {
            setSelectedProjectId(e.target.value);
            setPage(1);
          }}
        >
          {(projectsQuery.data || []).map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
      </div>

      {overviewQuery.data && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">
                Unresolved Groups
              </CardTitle>
            </CardHeader>
            <CardContent className="text-2xl font-bold text-destructive">
              {overviewQuery.data.unresolved_count}
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">
                Resolved Groups
              </CardTitle>
            </CardHeader>
            <CardContent className="text-2xl font-bold text-emerald-600 dark:text-emerald-400">
              {overviewQuery.data.resolved_count}
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">
                Total Events
              </CardTitle>
            </CardHeader>
            <CardContent className="text-2xl font-bold">{overviewQuery.data.total_events}</CardContent>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">
                Events (24h)
              </CardTitle>
            </CardHeader>
            <CardContent className="text-2xl font-bold">
              {overviewQuery.data.events_last_24h}
            </CardContent>
          </Card>
        </div>
      )}

      <Card>
        <CardHeader className="space-y-4">
          <CardTitle>Error Groups</CardTitle>
          <div className="grid gap-3 md:grid-cols-5">
            <div className="relative md:col-span-2">
              <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
              <Input
                placeholder="Search exception, message, culprit..."
                className="pl-8"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
              />
            </div>

            <select
              className="h-9 rounded-md border border-input bg-background px-3 py-1 text-sm"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All Statuses</option>
              <option value="unresolved">Unresolved</option>
              <option value="resolved">Resolved</option>
              <option value="ignored">Ignored</option>
            </select>

            <select
              className="h-9 rounded-md border border-input bg-background px-3 py-1 text-sm"
              value={levelFilter}
              onChange={(e) => {
                setLevelFilter(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All Levels</option>
              <option value="fatal">Fatal</option>
              <option value="error">Error</option>
              <option value="warning">Warning</option>
            </select>

            <select
              className="h-9 rounded-md border border-input bg-background px-3 py-1 text-sm"
              value={sort}
              onChange={(e) => setSort(e.target.value)}
            >
              <option value="last_seen">Sort: Last Seen</option>
              <option value="event_count">Sort: Frequency</option>
              <option value="first_seen">Sort: First Seen</option>
            </select>
          </div>
        </CardHeader>

        <CardContent>
          {!selectedProjectId ? (
            <p className="text-sm text-muted-foreground">
              Create a project first to ingest and view errors.
            </p>
          ) : groupsQuery.isLoading ? (
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" />
              <span>Loading error groups...</span>
            </div>
          ) : !groupsQuery.data?.items.length ? (
            <p className="text-sm text-muted-foreground">No matching error groups found.</p>
          ) : (
            <div className="space-y-4">
              <div className="divide-y">
                {groupsQuery.data.items.map((grp) => (
                  <div
                    key={grp.id}
                    className="flex flex-wrap items-center justify-between gap-4 py-3.5"
                  >
                    <div className="space-y-1 min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <AlertTriangle className="h-4 w-4 text-destructive shrink-0" />
                        <Link
                          to={`/projects/${selectedProjectId}/errors/${grp.id}`}
                          className="font-semibold hover:underline truncate"
                        >
                          {grp.title}
                        </Link>
                        <Badge
                          variant={
                            grp.status === "resolved"
                              ? "success"
                              : grp.status === "ignored"
                                ? "secondary"
                                : "destructive"
                          }
                        >
                          {grp.status}
                        </Badge>
                        <Badge variant="outline">{grp.level}</Badge>
                      </div>
                      <p className="text-xs text-muted-foreground">
                        {grp.culprit || grp.exception_type} ·{" "}
                        <strong>{grp.event_count}</strong> event(s) · Last seen{" "}
                        {new Date(grp.last_seen).toLocaleString()}
                      </p>
                    </div>

                    <div className="flex items-center gap-1.5">
                      {grp.status !== "resolved" && (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            statusMutation.mutate({ groupId: grp.id, status: "resolved" })
                          }
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          <span>Resolve</span>
                        </Button>
                      )}
                      {grp.status !== "ignored" && (
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() =>
                            statusMutation.mutate({ groupId: grp.id, status: "ignored" })
                          }
                        >
                          <EyeOff className="h-3.5 w-3.5" />
                          <span>Ignore</span>
                        </Button>
                      )}
                    </div>
                  </div>
                ))}
              </div>

              <div className="flex items-center justify-between border-t pt-3 text-xs text-muted-foreground">
                <span>
                  Page {page} of {totalPages} ({groupsQuery.data.total} total)
                </span>
                <div className="flex gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={page <= 1}
                    onClick={() => setPage((p) => p - 1)}
                  >
                    Previous
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={page >= totalPages}
                    onClick={() => setPage((p) => p + 1)}
                  >
                    Next
                  </Button>
                </div>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
