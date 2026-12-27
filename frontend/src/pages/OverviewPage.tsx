import { RefreshCw } from "lucide-react";

import { useHealthQuery } from "@/api/health";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export function OverviewPage() {
  const { data, isLoading, isError, error, refetch, isFetching } = useHealthQuery();

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">TraceIQ Platform Overview</h1>
          <p className="text-sm text-muted-foreground">
            Live infrastructure readiness reported from the FastAPI backend.
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={() => refetch()} disabled={isFetching}>
          <RefreshCw className={`h-4 w-4 ${isFetching ? "animate-spin" : ""}`} />
          <span>Refresh Health</span>
        </Button>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">API Gateway</CardTitle>
            {isLoading ? (
              <Badge variant="secondary">Checking</Badge>
            ) : isError ? (
              <Badge variant="destructive">Unreachable</Badge>
            ) : data?.status === "ok" ? (
              <Badge variant="success">Healthy</Badge>
            ) : (
              <Badge variant="warning">Degraded</Badge>
            )}
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">
              {isLoading ? "..." : isError ? "Offline" : data?.status.toUpperCase()}
            </div>
            <p className="mt-1 text-xs text-muted-foreground">
              {isError
                ? error instanceof Error
                  ? error.message
                  : "Backend API unreachable"
                : `Environment: ${data?.environment ?? "unknown"}`}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">PostgreSQL</CardTitle>
            <Badge
              variant={
                data?.dependencies.database.status === "up" ? "success" : "destructive"
              }
            >
              {data?.dependencies.database.status ?? "unknown"}
            </Badge>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">
              {data?.dependencies.database.status === "up" ? "Connected" : "Unavailable"}
            </div>
            <p className="mt-1 truncate text-xs text-muted-foreground">
              {data?.dependencies.database.error ?? "Primary relational store"}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Redis Broker</CardTitle>
            <Badge
              variant={data?.dependencies.redis.status === "up" ? "success" : "destructive"}
            >
              {data?.dependencies.redis.status ?? "unknown"}
            </Badge>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">
              {data?.dependencies.redis.status === "up" ? "Connected" : "Unavailable"}
            </div>
            <p className="mt-1 truncate text-xs text-muted-foreground">
              {data?.dependencies.redis.error ?? "Celery queue & Pub/Sub"}
            </p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
