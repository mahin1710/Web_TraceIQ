import { Navigate, Route, Routes } from "react-router-dom";

import { AppShell } from "@/components/layout/AppShell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { OverviewPage } from "@/pages/OverviewPage";

function ModulePlaceholder({ title }: { title: string }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent className="text-sm text-muted-foreground">
        This module is scheduled for implementation in an upcoming phase.
      </CardContent>
    </Card>
  );
}

export function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route path="/" element={<OverviewPage />} />
        <Route path="/errors" element={<ModulePlaceholder title="Application Error Tracking" />} />
        <Route path="/performance" element={<ModulePlaceholder title="API Performance Monitoring" />} />
        <Route path="/traces" element={<ModulePlaceholder title="Distributed Tracing" />} />
        <Route path="/servers" element={<ModulePlaceholder title="Server Health Monitoring" />} />
        <Route path="/logs" element={<ModulePlaceholder title="Centralized Logs" />} />
        <Route path="/alerts" element={<ModulePlaceholder title="Alert & Incident Management" />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}

export default App;
