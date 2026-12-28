import React, { useState } from "react";
import { Link } from "react-router-dom";
import { Loader2 } from "lucide-react";

import { authApi, getApiErrorMessage } from "@/api/auth";
import { AuthLayout } from "@/components/auth/AuthLayout";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setIsSubmitting(true);
    try {
      const res = await authApi.forgotPassword(email);
      setSuccess(res.message);
    } catch (err) {
      setError(getApiErrorMessage(err, "Unable to process request."));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthLayout
      title="Forgot password"
      subtitle="Enter your email address and we'll send password reset instructions."
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && (
          <div className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
            {error}
          </div>
        )}
        {success && (
          <div className="rounded-md border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-700 dark:text-emerald-300">
            {success}
          </div>
        )}

        <div className="space-y-1.5">
          <Label htmlFor="email">Email</Label>
          <Input
            id="email"
            type="email"
            required
            placeholder="you@company.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </div>

        <Button type="submit" className="w-full" disabled={isSubmitting}>
          {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
          <span>{isSubmitting ? "Sending..." : "Send reset instructions"}</span>
        </Button>

        <div className="flex justify-between text-sm text-muted-foreground">
          <Link to="/login" className="hover:text-foreground hover:underline">
            Back to sign in
          </Link>
          <Link to="/reset-password" className="text-primary hover:underline">
            Have a reset token?
          </Link>
        </div>
      </form>
    </AuthLayout>
  );
}
