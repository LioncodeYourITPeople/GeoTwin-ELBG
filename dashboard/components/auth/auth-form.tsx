"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { useTranslations } from "next-intl";

import { AppBrand } from "@/components/app-brand";
import { LocaleThemeControls } from "@/components/locale-theme-controls";
import { resolvePostAuthRedirect } from "@/lib/auth-redirect";
import { FormErrorSummary, FormField } from "@/components/ui/form-field";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardFooter,
  CardHeader,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { PILOT_LABELS, PILOT_REALMS, type PilotRealm } from "@/lib/pilots";

type AuthFormProps = {
  initialTab?: "login" | "signup";
};

function PilotSelect({
  id,
  disabled,
  value,
  onChange,
}: {
  id: string;
  disabled?: boolean;
  value: PilotRealm;
  onChange: (value: PilotRealm) => void;
}) {
  const t = useTranslations("auth");
  return (
    <FormField id={id} label={t("pilot_municipality")} required>
      {(fieldProps) => (
        <select
          {...fieldProps}
          name="realm"
          value={value}
          disabled={disabled}
          onChange={(event) => onChange(event.target.value as PilotRealm)}
          className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {PILOT_REALMS.map((realm) => (
            <option key={realm} value={realm}>
              {PILOT_LABELS[realm]}
            </option>
          ))}
        </select>
      )}
    </FormField>
  );
}

export function AuthForm({ initialTab = "login" }: AuthFormProps) {
  const t = useTranslations("auth");
  const router = useRouter();
  const searchParams = useSearchParams();
  const redirectTo = resolvePostAuthRedirect(searchParams.get("next"));
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(false);
  const [loginRealm, setLoginRealm] = useState<PilotRealm>("nestos");
  const [signupRealm, setSignupRealm] = useState<PilotRealm>("nestos");

  async function handleLogin(formData: FormData) {
    setLoading(true);
    setError(null);
    setFieldErrors({});

    const response = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: formData.get("username"),
        password: formData.get("password"),
        rememberMe: formData.get("rememberMe") === "on",
        realm: formData.get("realm") ?? loginRealm,
      }),
    });

    const payload = (await response.json()) as { error?: string };
    setLoading(false);

    if (!response.ok) {
      setError(payload.error ?? t("unable_to_sign_in"));
      return;
    }

    router.push(redirectTo);
    router.refresh();
  }

  async function handleSignup(formData: FormData) {
    setLoading(true);
    setError(null);
    setFieldErrors({});

    const password = String(formData.get("password") ?? "");
    const confirmPassword = String(formData.get("confirmPassword") ?? "");

    if (password !== confirmPassword) {
      setLoading(false);
      setFieldErrors({ "signup-confirm-password": t("passwords_do_not_match") });
      return;
    }

    const response = await fetch("/api/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        email: formData.get("email"),
        username: formData.get("username"),
        firstName: formData.get("firstName"),
        lastName: formData.get("lastName"),
        password,
        realm: formData.get("realm") ?? signupRealm,
      }),
    });

    const payload = (await response.json()) as { error?: string };
    setLoading(false);

    if (!response.ok) {
      setError(payload.error ?? t("unable_to_create_account"));
      return;
    }

    router.push(redirectTo);
    router.refresh();
  }

  return (
    <Card className="w-full max-w-md border-border/60 shadow-lg">
      <CardHeader className="space-y-4 text-center">
        <AppBrand className="mx-auto" size="lg" />
      </CardHeader>
      <CardContent>
        <Tabs defaultValue={initialTab}>
          <TabsList className="grid w-full grid-cols-2">
            <TabsTrigger value="login">{t("sign_in")}</TabsTrigger>
            <TabsTrigger value="signup">{t("create_account")}</TabsTrigger>
          </TabsList>

          <TabsContent value="login" className="mt-6">
            <form action={handleLogin} className="space-y-4">
              <PilotSelect
                id="login-realm"
                disabled={loading}
                value={loginRealm}
                onChange={setLoginRealm}
              />
              <FormField id="login-username" label={t("email_or_username")} required>
                {(fieldProps) => (
                  <Input
                    {...fieldProps}
                    name="username"
                    autoComplete="username"
                    required
                    disabled={loading}
                  />
                )}
              </FormField>
              <FormField id="login-password" label={t("password")} required>
                {(fieldProps) => (
                  <Input
                    {...fieldProps}
                    name="password"
                    type="password"
                    autoComplete="current-password"
                    required
                    disabled={loading}
                  />
                )}
              </FormField>
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <input
                    id="login-remember-me"
                    name="rememberMe"
                    type="checkbox"
                    disabled={loading}
                    className="size-4 rounded border border-input accent-primary"
                  />
                  <Label
                    htmlFor="login-remember-me"
                    className="cursor-pointer font-normal"
                  >
                    {t("remember_me")}
                  </Label>
                </div>
                <Link
                  href="/forgot-password"
                  className="text-sm text-primary hover:underline"
                >
                  {t("forgot_password")}
                </Link>
              </div>
              {error ? (
                <FormErrorSummary title={t("unable_to_sign_in")} errors={[error]} />
              ) : null}
              <Button type="submit" className="w-full" disabled={loading}>
                {loading ? t("signing_in") : t("sign_in")}
              </Button>
            </form>
          </TabsContent>

          <TabsContent value="signup" className="mt-6">
            <form action={handleSignup} className="space-y-4">
              <PilotSelect
                id="signup-realm"
                disabled={loading}
                value={signupRealm}
                onChange={setSignupRealm}
              />
              <div className="grid gap-4 sm:grid-cols-2">
                <FormField id="signup-first-name" label={t("first_name")}>
                  {(fieldProps) => (
                    <Input
                      {...fieldProps}
                      name="firstName"
                      autoComplete="given-name"
                      disabled={loading}
                    />
                  )}
                </FormField>
                <FormField id="signup-last-name" label={t("last_name")}>
                  {(fieldProps) => (
                    <Input
                      {...fieldProps}
                      name="lastName"
                      autoComplete="family-name"
                      disabled={loading}
                    />
                  )}
                </FormField>
              </div>
              <FormField id="signup-email" label={t("email")} required>
                {(fieldProps) => (
                  <Input
                    {...fieldProps}
                    name="email"
                    type="email"
                    autoComplete="email"
                    required
                    disabled={loading}
                  />
                )}
              </FormField>
              <FormField id="signup-username" label={t("username")}>
                {(fieldProps) => (
                  <Input
                    {...fieldProps}
                    name="username"
                    autoComplete="username"
                    placeholder={t("defaults_to_email")}
                    disabled={loading}
                  />
                )}
              </FormField>
              <FormField id="signup-password" label={t("password")} required>
                {(fieldProps) => (
                  <Input
                    {...fieldProps}
                    name="password"
                    type="password"
                    autoComplete="new-password"
                    minLength={8}
                    required
                    disabled={loading}
                  />
                )}
              </FormField>
              <FormField
                id="signup-confirm-password"
                label={t("confirm_password")}
                required
                error={fieldErrors["signup-confirm-password"]}
              >
                {(fieldProps) => (
                  <Input
                    {...fieldProps}
                    name="confirmPassword"
                    type="password"
                    autoComplete="new-password"
                    minLength={8}
                    required
                    disabled={loading}
                  />
                )}
              </FormField>
              {error ? (
                <FormErrorSummary title={t("unable_to_create_account")} errors={[error]} />
              ) : null}
              <Button type="submit" className="w-full" disabled={loading}>
                {loading ? t("creating_account") : t("create_account")}
              </Button>
            </form>
          </TabsContent>
        </Tabs>
      </CardContent>
      <CardFooter className="flex-col gap-2 text-center text-sm text-muted-foreground">
        <LocaleThemeControls />
        <p>
          {t("dev_login", {
            credentials: "demo / demo1234",
            command: "make keycloak.reimport",
          })}
        </p>
        <p>{t("dev_login_hint")}</p>
      </CardFooter>
    </Card>
  );
}

export function AuthPageShell({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <main
      id="main-content"
      tabIndex={-1}
      className="relative flex min-h-full flex-1 items-center justify-center overflow-hidden bg-muted/40 px-4 py-12"
    >
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_top,_rgba(16,185,129,0.12),_transparent_45%),radial-gradient(circle_at_bottom_right,_rgba(14,165,233,0.12),_transparent_40%)]" aria-hidden />
      <div className="relative z-10 w-full max-w-md">{children}</div>
    </main>
  );
}
