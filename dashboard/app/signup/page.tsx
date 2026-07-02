import { Suspense } from "react";

import { AuthForm, AuthPageShell } from "@/components/auth/auth-form";

export default function SignupPage() {
  return (
    <AuthPageShell>
      <Suspense fallback={null}>
        <AuthForm initialTab="signup" />
      </Suspense>
    </AuthPageShell>
  );
}
