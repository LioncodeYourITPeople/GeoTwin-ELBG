"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";

import { FormErrorSummary, FormField } from "@/components/ui/form-field";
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
import { PILOT_LABELS, PILOT_REALMS, type PilotRealm } from "@/lib/pilots";

export function ForgotPasswordForm() {
  const t = useTranslations("auth");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [realm, setRealm] = useState<PilotRealm>("nestos");

  async function handleSubmit(formData: FormData) {
    setLoading(true);
    setError(null);
    setSuccess(null);

    const response = await fetch("/api/auth/forgot-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        identifier: formData.get("identifier"),
        realm: formData.get("realm") ?? realm,
      }),
    });

    const payload = (await response.json()) as {
      error?: string;
      message?: string;
    };
    setLoading(false);

    if (!response.ok) {
      setError(payload.error ?? t("unable_to_reset"));
      return;
    }

    setSuccess(payload.message ?? t("reset_sent"));
  }

  return (
    <Card className="w-full max-w-md border-border/60 shadow-lg">
      <CardHeader className="space-y-2 text-center">
        <CardTitle className="text-xl">{t("reset_password")}</CardTitle>
        <CardDescription>{t("reset_instructions")}</CardDescription>
      </CardHeader>
      <CardContent>
        <form action={handleSubmit} className="space-y-4">
          <FormField id="forgot-realm" label={t("pilot_municipality")} required>
            {(fieldProps) => (
              <select
                {...fieldProps}
                name="realm"
                value={realm}
                disabled={loading || Boolean(success)}
                onChange={(event) => setRealm(event.target.value as PilotRealm)}
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                {PILOT_REALMS.map((pilot) => (
                  <option key={pilot} value={pilot}>
                    {PILOT_LABELS[pilot]}
                  </option>
                ))}
              </select>
            )}
          </FormField>
          <FormField id="forgot-identifier" label={t("email_or_username")} required>
            {(fieldProps) => (
              <Input
                {...fieldProps}
                name="identifier"
                autoComplete="username"
                required
                disabled={loading || Boolean(success)}
              />
            )}
          </FormField>
          {error ? (
            <FormErrorSummary title={t("unable_to_reset")} errors={[error]} />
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
            {loading ? t("sending") : t("send_reset")}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
