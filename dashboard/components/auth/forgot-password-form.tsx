"use client";

import { useState } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export function ForgotPasswordForm() {
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(formData: FormData) {
    setLoading(true);
    setError(null);
    setSuccess(null);

    const response = await fetch("/api/auth/forgot-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        identifier: formData.get("identifier"),
      }),
    });

    const payload = (await response.json()) as {
      error?: string;
      message?: string;
    };
    setLoading(false);

    if (!response.ok) {
      setError(payload.error ?? "Unable to request password reset");
      return;
    }

    setSuccess(
      payload.message ??
        "If an account exists for that email or username, password reset instructions have been sent.",
    );
  }

  return (
    <Card className="w-full max-w-md border-border/60 shadow-lg">
      <CardHeader className="space-y-2 text-center">
        <CardTitle className="text-xl">Reset password</CardTitle>
        <CardDescription>
          Enter your email or username and we&apos;ll send reset instructions if
          an account exists.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form action={handleSubmit} className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="forgot-identifier">Email or username</Label>
            <Input
              id="forgot-identifier"
              name="identifier"
              autoComplete="username"
              required
              disabled={loading || Boolean(success)}
            />
          </div>
          {error ? (
            <Alert variant="destructive">
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          ) : null}
          {success ? (
            <Alert>
              <AlertDescription>{success}</AlertDescription>
            </Alert>
          ) : null}
          <Button
            type="submit"
            className="w-full"
            disabled={loading || Boolean(success)}
          >
            {loading ? "Sending..." : "Send reset instructions"}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
