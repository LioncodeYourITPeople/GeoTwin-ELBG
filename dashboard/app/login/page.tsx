import { Suspense } from "react";

import { AuthForm, AuthPageShell } from "@/components/auth/auth-form";

export default function LoginPage() {
  return (
    <AuthPageShell>
      <Suspense fallback={null}>
        <AuthForm initialTab="login" />
      </Suspense>
    </AuthPageShell>
  );
}
