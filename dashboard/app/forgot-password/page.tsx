import Link from "next/link";
import { getTranslations } from "next-intl/server";

import { AuthPageShell } from "@/components/auth/auth-form";
import { ForgotPasswordForm } from "@/components/auth/forgot-password-form";
import { LocaleThemeControls } from "@/components/locale-theme-controls";

export default async function ForgotPasswordPage() {
  const t = await getTranslations("auth");

  return (
    <AuthPageShell>
      <div className="space-y-4">
        <ForgotPasswordForm />
        <div className="flex flex-col items-center gap-3">
          <LocaleThemeControls />
          <p className="text-center text-sm text-muted-foreground">
            <Link href="/login" className="text-primary hover:underline">
              {t("back_to_sign_in")}
            </Link>
          </p>
        </div>
      </div>
    </AuthPageShell>
  );
}
