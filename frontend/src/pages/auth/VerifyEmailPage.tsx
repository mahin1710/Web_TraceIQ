import React, { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { CheckCircle2, Loader2 } from "lucide-react";

import { authApi, getApiErrorMessage } from "@/api/auth";
import { AuthLayout } from "@/components/auth/AuthLayout";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/context/AuthContext";

export function VerifyEmailPage() {
  const [searchParams] = useSearchParams();
  const initialToken = searchParams.get("token") || "";
  const { isAuthenticated, refreshUser } = useAuth();

  const [token, setToken] = useState(initialToken);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const verify = useCallback(
    async (value: string) => {
      setError(null);
      setSuccess(null);
      setIsSubmitting(true);
      try {
        await authApi.confirmEmailVerification(value);
        if (isAuthenticated) {
          await refreshUser();
        }
        setSuccess("Your email address has been verified.");
      } catch (err) {
        setError(getApiErrorMessage(err, "Email verification failed."));
      } finally {
        setIsSubmitting(false);
      }
    },
    [isAuthenticated, refreshUser]
  );

  useEffect(() => {
    if (initialToken) {
      verify(initialToken);
    }
  }, [initialToken, verify]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await verify(token);
  };

  return (
    <AuthLayout title="Verify your email" subtitle="Confirm your email address using the verification token.">
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && (
          <div className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
            {error}
          </div>
        )}
        {success && (
          <div className="flex items-center gap-2 rounded-md border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-700 dark:text-emerald-300">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{success}</span>
          </div>
        )}

        <div className="space-y-1.5">
          <Label htmlFor="token">Verification Token</Label>
          <Input
            id="token"
            type="text"
            required
            placeholder="Paste verification token"
            value={token}
            onChange={(e) => setToken(e.target.value)}
          />
        </div>

        <Button type="submit" className="w-full" disabled={isSubmitting}>
          {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
          <span>{isSubmitting ? "Verifying..." : "Verify email"}</span>
        </Button>

        <p className="text-center text-sm text-muted-foreground">
          <Link to={isAuthenticated ? "/profile" : "/login"} className="text-primary hover:underline">
            {isAuthenticated ? "Return to profile" : "Back to sign in"}
          </Link>
        </p>
      </form>
    </AuthLayout>
  );
}
