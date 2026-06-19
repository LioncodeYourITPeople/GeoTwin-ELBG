import { AuthForm, AuthPageShell } from "@/components/auth/auth-form";

export default function LoginPage() {
  return (
    <AuthPageShell>
      <AuthForm initialTab="login" />
    </AuthPageShell>
  );
}
