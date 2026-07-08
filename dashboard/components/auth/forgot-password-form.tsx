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

export function ForgotPasswordForm() {
  const t = useTranslations("auth");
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
      setError(payload.error ?? t("unable_to_reset"));
      return;
    }

    setSuccess(payload.message ?? t("reset_sent"));
  }

  return (
    <Card className="w-full max-w-md border-border/60 shadow-lg">
      <CardHeader className="space-y-2 text-center">
        <CardTitle className="text-xl">{t("reset_password")}</CardTitle>
        <CardDescription>
          {t("reset_instructions")}
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form action={handleSubmit} className="space-y-4">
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
