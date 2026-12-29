import React, { useEffect, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { CheckCircle2, Loader2, Trash2 } from "lucide-react";

import { getApiErrorMessage } from "@/api/auth";
import { orgApi } from "@/api/organizations";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useOrg } from "@/context/OrgContext";

export function OrgSettingsPage() {
  const { activeOrg, refreshOrgs } = useOrg();

  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [description, setDescription] = useState("");
  const [billingEmail, setBillingEmail] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (activeOrg) {
      setName(activeOrg.name);
      setSlug(activeOrg.slug);
      setDescription(activeOrg.description || "");
      setBillingEmail(activeOrg.billing_email || "");
    }
  }, [activeOrg]);

  const canEdit = activeOrg?.my_role === "owner" || activeOrg?.my_role === "admin";
  const isOwner = activeOrg?.my_role === "owner";

  const updateMutation = useMutation({
    mutationFn: () =>
      orgApi.updateOrg(activeOrg!.id, {
        name,
        slug,
        description,
        billing_email: billingEmail || undefined,
      }),
    onSuccess: async () => {
      setErr(null);
      setMsg("Organization settings saved.");
      await refreshOrgs();
    },
    onError: (e) => {
      setMsg(null);
      setErr(getApiErrorMessage(e, "Failed to update settings."));
    },
  });

  const deleteMutation = useMutation({
    mutationFn: () => orgApi.deleteOrg(activeOrg!.id),
    onSuccess: async () => {
      await refreshOrgs();
    },
    onError: (e) => {
      setErr(getApiErrorMessage(e, "Failed to delete organization."));
    },
  });

  if (!activeOrg) {
    return (
      <Card>
        <CardContent className="py-6 text-sm text-muted-foreground">
          Select or create an organization to manage its settings.
        </CardContent>
      </Card>
    );
  }

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    updateMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Organization Settings</h1>
        <p className="text-sm text-muted-foreground">
          Configure workspace identity, billing contact, and lifecycle for {activeOrg.name}.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>General Settings</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4 max-w-xl">
            {err && (
              <div className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {err}
              </div>
            )}
            {msg && (
              <div className="flex items-center gap-2 rounded-md border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-700 dark:text-emerald-300">
                <CheckCircle2 className="h-4 w-4" />
                <span>{msg}</span>
              </div>
            )}

            <div className="space-y-1.5">
              <Label htmlFor="settingsName">Organization Name</Label>
              <Input
                id="settingsName"
                required
                disabled={!canEdit}
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="settingsSlug">Slug</Label>
              <Input
                id="settingsSlug"
                required
                disabled={!canEdit}
                value={slug}
                onChange={(e) => setSlug(e.target.value)}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="settingsBilling">Billing Email</Label>
              <Input
                id="settingsBilling"
                type="email"
                disabled={!canEdit}
                value={billingEmail}
                onChange={(e) => setBillingEmail(e.target.value)}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="settingsDesc">Description</Label>
              <Input
                id="settingsDesc"
                disabled={!canEdit}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </div>

            {canEdit ? (
              <Button type="submit" disabled={updateMutation.isPending}>
                {updateMutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
                <span>Save Settings</span>
              </Button>
            ) : (
              <p className="text-xs text-muted-foreground">
                Only Organization Owners and Admins can modify settings.
              </p>
            )}
          </form>
        </CardContent>
      </Card>

      {isOwner && (
        <Card className="border-destructive/40">
          <CardHeader>
            <CardTitle className="text-destructive">Danger Zone</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-wrap items-center justify-between gap-4">
            <p className="text-sm text-muted-foreground">
              Permanently delete <strong>{activeOrg.name}</strong> and all associated data.
            </p>
            <Button
              variant="destructive"
              disabled={deleteMutation.isPending}
              onClick={() => deleteMutation.mutate()}
            >
              <Trash2 className="h-4 w-4" />
              <span>Delete Organization</span>
            </Button>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
