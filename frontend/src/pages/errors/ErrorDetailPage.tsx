import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, CheckCircle2, EyeOff, Loader2, RotateCcw } from "lucide-react";
import { Link, useParams } from "react-router-dom";

import { ErrorGroupStatus, errorsApi } from "@/api/errors";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export function ErrorDetailPage() {
  const { projectId, groupId } = useParams<{ projectId: string; groupId: string }>();
  const queryClient = useQueryClient();
  const [eventsPage, setEventsPage] = useState(1);

  const detailQuery = useQuery({
    queryKey: ["error-detail", projectId, groupId],
    queryFn: () => errorsApi.getGroupDetail(projectId!, groupId!),
    enabled: Boolean(projectId && groupId),
  });

  const eventsQuery = useQuery({
    queryKey: ["error-events", projectId, groupId, eventsPage],
    queryFn: () => errorsApi.listGroupEvents(projectId!, groupId!, eventsPage, 10),
    enabled: Boolean(projectId && groupId),
  });

  const statusMutation = useMutation({
    mutationFn: (status: ErrorGroupStatus) =>
      errorsApi.updateStatus(projectId!, groupId!, status),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["error-detail", projectId, groupId] });
      await queryClient.invalidateQueries({ queryKey: ["error-groups", projectId] });
    },
  });

  if (detailQuery.isLoading) {
    return (
      <div className="flex items-center gap-2 text-sm text-muted-foreground">
        <Loader2 className="h-4 w-4 animate-spin" />
        <span>Loading error details...</span>
      </div>
    );
  }

  if (detailQuery.isError || !detailQuery.data) {
    return (
      <Card>
        <CardContent className="py-6 text-sm text-destructive">
          Error group not found or access denied.
        </CardContent>
      </Card>
    );
  }

  const { group, latest_event: latest } = detailQuery.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <Link
            to="/errors"
            className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Back to Errors</span>
          </Link>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-xl font-bold tracking-tight">{group.title}</h1>
            <Badge
              variant={
                group.status === "resolved"
                  ? "success"
                  : group.status === "ignored"
                    ? "secondary"
                    : "destructive"
              }
            >
              {group.status}
            </Badge>
            <Badge variant="outline">{group.level}</Badge>
          </div>
          <p className="text-xs text-muted-foreground">
            First seen {new Date(group.first_seen).toLocaleString()} · Last seen{" "}
            {new Date(group.last_seen).toLocaleString()} ·{" "}
            <strong>{group.event_count}</strong> total occurrence(s)
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {group.status !== "resolved" && (
            <Button
              size="sm"
              onClick={() => statusMutation.mutate("resolved")}
              disabled={statusMutation.isPending}
            >
              <CheckCircle2 className="h-4 w-4" />
              <span>Resolve</span>
            </Button>
          )}
          {group.status !== "ignored" && (
            <Button
              size="sm"
              variant="outline"
              onClick={() => statusMutation.mutate("ignored")}
              disabled={statusMutation.isPending}
            >
              <EyeOff className="h-4 w-4" />
              <span>Ignore</span>
            </Button>
          )}
          {group.status !== "unresolved" && (
            <Button
              size="sm"
              variant="outline"
              onClick={() => statusMutation.mutate("unresolved")}
              disabled={statusMutation.isPending}
            >
              <RotateCcw className="h-4 w-4" />
              <span>Reopen</span>
            </Button>
          )}
        </div>
      </div>

      {latest && (
        <>
          <div className="grid gap-4 md:grid-cols-4">
            <Card>
              <CardHeader className="pb-1">
                <CardTitle className="text-xs text-muted-foreground">Environment</CardTitle>
              </CardHeader>
              <CardContent className="text-sm font-medium">{latest.environment_name}</CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-1">
                <CardTitle className="text-xs text-muted-foreground">Release</CardTitle>
              </CardHeader>
              <CardContent className="text-sm font-medium">{latest.release || "—"}</CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-1">
                <CardTitle className="text-xs text-muted-foreground">Trace ID</CardTitle>
              </CardHeader>
              <CardContent className="font-mono text-xs">{latest.trace_id || "—"}</CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-1">
                <CardTitle className="text-xs text-muted-foreground">User Identifier</CardTitle>
              </CardHeader>
              <CardContent className="text-sm font-medium">
                {latest.user_identifier || "Anonymous"}
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Stack Trace Viewer</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {latest.stack_trace.length === 0 ? (
                <p className="text-sm text-muted-foreground">No stack frames captured.</p>
              ) : (
                <div className="space-y-2">
                  {latest.stack_trace.map((frame, idx) => (
                    <div
                      key={`${frame.file_name}-${idx}`}
                      className="rounded-md border bg-slate-950 p-3 font-mono text-xs text-slate-100"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2 text-slate-300">
                        <span>
                          {frame.file_name}
                          {frame.line_number != null ? `:${frame.line_number}` : ""}
                        </span>
                        <span className="text-blue-400">in {frame.function_name}</span>
                      </div>
                      {frame.code_context && (
                        <pre className="mt-2 overflow-x-auto text-emerald-300">
                          {frame.code_context}
                        </pre>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          {(latest.request_url || latest.request_context) && (
            <Card>
              <CardHeader>
                <CardTitle>Request Context (Scrubbed)</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-xs">
                {latest.request_url && (
                  <p className="font-mono">
                    <Badge variant="outline" className="mr-2">
                      {latest.http_method || "HTTP"}
                    </Badge>
                    {latest.request_url}
                  </p>
                )}
                {latest.request_context && (
                  <pre className="overflow-x-auto rounded-md bg-muted p-3">
                    {JSON.stringify(latest.request_context, null, 2)}
                  </pre>
                )}
              </CardContent>
            </Card>
          )}
        </>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Recent Occurrences ({eventsQuery.data?.total ?? 0})</CardTitle>
        </CardHeader>
        <CardContent>
          {!eventsQuery.data?.items.length ? (
            <p className="text-sm text-muted-foreground">No events recorded.</p>
          ) : (
            <div className="divide-y text-xs">
              {eventsQuery.data.items.map((evt) => (
                <div key={evt.id} className="flex flex-wrap items-center justify-between py-2.5">
                  <div className="space-y-0.5">
                    <p className="font-medium text-sm">{evt.message}</p>
                    <p className="text-muted-foreground">
                      Env: {evt.environment_name} · Release: {evt.release || "—"} · Trace:{" "}
                      {evt.trace_id || "—"}
                    </p>
                  </div>
                  <span className="text-muted-foreground">
                    {new Date(evt.occurred_at).toLocaleString()}
                  </span>
                </div>
              ))}
            </div>
          )}

          {eventsQuery.data && eventsQuery.data.total > 10 && (
            <div className="mt-3 flex justify-end gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={eventsPage <= 1}
                onClick={() => setEventsPage((p) => p - 1)}
              >
                Previous
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={eventsPage * 10 >= eventsQuery.data.total}
                onClick={() => setEventsPage((p) => p + 1)}
              >
                Next
              </Button>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
