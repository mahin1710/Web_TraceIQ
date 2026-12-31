import { Navigate, Route, Routes } from "react-router-dom";

import { ProtectedRoute, PublicOnlyRoute } from "@/components/auth/ProtectedRoute";
import { AppShell } from "@/components/layout/AppShell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ForgotPasswordPage } from "@/pages/auth/ForgotPasswordPage";
import { LoginPage } from "@/pages/auth/LoginPage";
import { RegisterPage } from "@/pages/auth/RegisterPage";
import { ResetPasswordPage } from "@/pages/auth/ResetPasswordPage";
import { VerifyEmailPage } from "@/pages/auth/VerifyEmailPage";
import { ErrorDetailPage } from "@/pages/errors/ErrorDetailPage";
import { ErrorsPage } from "@/pages/errors/ErrorsPage";
import { InvitationsPage } from "@/pages/org/InvitationsPage";
import { OrgOverviewPage } from "@/pages/org/OrgOverviewPage";
import { OrgSettingsPage } from "@/pages/org/OrgSettingsPage";
import { RoleManagementPage } from "@/pages/org/RoleManagementPage";
import { TeamMembersPage } from "@/pages/org/TeamMembersPage";
import { ProjectDetailPage } from "@/pages/projects/ProjectDetailPage";
import { ProjectsPage } from "@/pages/projects/ProjectsPage";
import { OverviewPage } from "@/pages/OverviewPage";
import { ProfilePage } from "@/pages/ProfilePage";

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
      <Route element={<PublicOnlyRoute />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
      </Route>

      <Route path="/verify-email" element={<VerifyEmailPage />} />

      <Route element={<ProtectedRoute />}>
        <Route element={<AppShell />}>
          <Route path="/" element={<OverviewPage />} />
          <Route path="/projects" element={<ProjectsPage />} />
          <Route path="/projects/:projectId" element={<ProjectDetailPage />} />
          <Route path="/errors" element={<ErrorsPage />} />
          <Route path="/projects/:projectId/errors/:groupId" element={<ErrorDetailPage />} />
          <Route path="/performance" element={<ModulePlaceholder title="API Performance Monitoring" />} />
          <Route path="/traces" element={<ModulePlaceholder title="Distributed Tracing" />} />
          <Route path="/servers" element={<ModulePlaceholder title="Server Health Monitoring" />} />
          <Route path="/logs" element={<ModulePlaceholder title="Centralized Logs" />} />
          <Route path="/alerts" element={<ModulePlaceholder title="Alert & Incident Management" />} />
          <Route path="/org/overview" element={<OrgOverviewPage />} />
          <Route path="/org/members" element={<TeamMembersPage />} />
          <Route path="/org/invitations" element={<InvitationsPage />} />
          <Route path="/org/roles" element={<RoleManagementPage />} />
          <Route path="/org/settings" element={<OrgSettingsPage />} />
          <Route path="/profile" element={<ProfilePage />} />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default App;
