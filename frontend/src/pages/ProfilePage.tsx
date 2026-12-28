import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Loader2, LogOut, ShieldCheck, Trash2 } from "lucide-react";
import { Link } from "react-router-dom";

import { authApi, getApiErrorMessage } from "@/api/auth";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/context/AuthContext";

export function ProfilePage() {
  const { user, refreshUser, logoutAll } = useAuth();
  const queryClient = useQueryClient();

  const [fullName, setFullName] = useState(user?.full_name || "");
  const [jobTitle, setJobTitle] = useState(user?.job_title || "");
  const [profileMsg, setProfileMsg] = useState<string | null>(null);
  const [profileErr, setProfileErr] = useState<string | null>(null);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [pwMsg, setPwMsg] = useState<string | null>(null);
  const [pwErr, setPwErr] = useState<string | null>(null);

  const [verifyMsg, setVerifyMsg] = useState<string | null>(null);
  const [verifyErr, setVerifyErr] = useState<string | null>(null);

  const sessionsQuery = useQuery({
    queryKey: ["auth-sessions"],
    queryFn: authApi.listSessions,
  });

  const profileMutation = useMutation({
    mutationFn: () => authApi.updateProfile({ full_name: fullName, job_title: jobTitle }),
    onSuccess: async () => {
      setProfileErr(null);
      setProfileMsg("Profile updated.");
      await refreshUser();
    },
    onError: (err) => {
      setProfileMsg(null);
      setProfileErr(getApiErrorMessage(err, "Failed to update profile."));
    },
  });

  const passwordMutation = useMutation({
    mutationFn: () =>
      authApi.changePassword({ current_password: currentPassword, new_password: newPassword }),
    onSuccess: (res) => {
      setPwErr(null);
      setPwMsg(res.message);
      setCurrentPassword("");
      setNewPassword("");
      queryClient.invalidateQueries({ queryKey: ["auth-sessions"] });
    },
    onError: (err) => {
      setPwMsg(null);
      setPwErr(getApiErrorMessage(err, "Failed to change password."));
    },
  });

  const verifyRequestMutation = useMutation({
    mutationFn: authApi.requestEmailVerification,
    onSuccess: (res) => {
      setVerifyErr(null);
      setVerifyMsg(res.message);
    },
    onError: (err) => {
      setVerifyMsg(null);
      setVerifyErr(getApiErrorMessage(err, "Failed to request verification email."));
    },
  });

  const revokeMutation = useMutation({
    mutationFn: (sessionId: string) => authApi.revokeSession(sessionId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["auth-sessions"] });
    },
  });

  const handleProfileSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    profileMutation.mutate();
  };

  const handlePasswordSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    passwordMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">User Profile &amp; Security</h1>
        <p className="text-sm text-muted-foreground">
          Manage your account details, password, email verification, and active sessions.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0">
            <CardTitle>Profile Details</CardTitle>
            {user?.is_verified ? (
              <Badge variant="success">Verified</Badge>
            ) : (
              <Badge variant="warning">Unverified</Badge>
            )}
          </CardHeader>
          <CardContent className="space-y-4">
            {!user?.is_verified && (
              <div className="rounded-md border border-amber-500/30 bg-amber-500/10 p-3 text-sm">
                <p className="font-medium text-amber-800 dark:text-amber-200">
                  Your email address is not verified yet.
                </p>
                <div className="mt-2 flex flex-wrap gap-2">
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    disabled={verifyRequestMutation.isPending}
                    onClick={() => verifyRequestMutation.mutate()}
                  >
                    {verifyRequestMutation.isPending ? "Sending..." : "Resend verification"}
                  </Button>
                  <Button type="button" size="sm" variant="ghost" asChild>
                    <Link to="/verify-email">Enter token</Link>
                  </Button>
                </div>
                {verifyMsg && <p className="mt-2 text-xs text-emerald-700 dark:text-emerald-300">{verifyMsg}</p>}
                {verifyErr && <p className="mt-2 text-xs text-destructive">{verifyErr}</p>}
              </div>
            )}

            <form onSubmit={handleProfileSubmit} className="space-y-4">
              {profileErr && (
                <div className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                  {profileErr}
                </div>
              )}
              {profileMsg && (
                <div className="flex items-center gap-2 rounded-md border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-700 dark:text-emerald-300">
                  <CheckCircle2 className="h-4 w-4" />
                  <span>{profileMsg}</span>
                </div>
              )}

              <div className="space-y-1.5">
                <Label htmlFor="profileEmail">Email</Label>
                <Input id="profileEmail" type="email" value={user?.email || ""} disabled />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="profileName">Full Name</Label>
                <Input
                  id="profileName"
                  type="text"
                  required
                  minLength={2}
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="profileTitle">Job Title</Label>
                <Input
                  id="profileTitle"
                  type="text"
                  placeholder="e.g., Senior Backend Engineer"
                  value={jobTitle}
                  onChange={(e) => setJobTitle(e.target.value)}
                />
              </div>

              <Button type="submit" disabled={profileMutation.isPending}>
                {profileMutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
                <span>Save Profile</span>
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Change Password</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handlePasswordSubmit} className="space-y-4">
              {pwErr && (
                <div className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                  {pwErr}
                </div>
              )}
              {pwMsg && (
                <div className="flex items-center gap-2 rounded-md border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-700 dark:text-emerald-300">
                  <ShieldCheck className="h-4 w-4" />
                  <span>{pwMsg}</span>
                </div>
              )}

              <div className="space-y-1.5">
                <Label htmlFor="currentPassword">Current Password</Label>
                <Input
                  id="currentPassword"
                  type="password"
                  required
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="newPassword">New Password</Label>
                <Input
                  id="newPassword"
                  type="password"
                  required
                  minLength={8}
                  placeholder="Min 8 chars, include letter & number"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                />
              </div>

              <Button type="submit" disabled={passwordMutation.isPending}>
                {passwordMutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
                <span>Update Password</span>
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 space-y-0">
          <div>
            <CardTitle>Active Sessions</CardTitle>
            <p className="mt-1 text-xs text-muted-foreground">
              Manage devices and refresh-token sessions currently signed in to your account.
            </p>
          </div>
          <Button variant="destructive" size="sm" onClick={() => logoutAll()}>
            <LogOut className="h-4 w-4" />
            <span>Sign out all devices</span>
          </Button>
        </CardHeader>
        <CardContent>
          {sessionsQuery.isLoading ? (
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" />
              <span>Loading sessions...</span>
            </div>
          ) : sessionsQuery.isError ? (
            <p className="text-sm text-destructive">Failed to load active sessions.</p>
          ) : !sessionsQuery.data?.length ? (
            <p className="text-sm text-muted-foreground">No active sessions found.</p>
          ) : (
            <div className="divide-y">
              {sessionsQuery.data.map((session) => (
                <div
                  key={session.id}
                  className="flex flex-wrap items-center justify-between gap-3 py-3"
                >
                  <div className="space-y-0.5">
                    <div className="flex items-center gap-2 text-sm font-medium">
                      <span>{session.user_agent || "Unknown client"}</span>
                      {session.is_current && <Badge variant="success">Current</Badge>}
                    </div>
                    <p className="text-xs text-muted-foreground">
                      IP: {session.ip_address || "unknown"} · Created{" "}
                      {new Date(session.created_at).toLocaleString()}
                    </p>
                  </div>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={revokeMutation.isPending}
                    onClick={() => revokeMutation.mutate(session.id)}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    <span>Revoke</span>
                  </Button>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
