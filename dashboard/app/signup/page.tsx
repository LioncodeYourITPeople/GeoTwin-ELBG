import { AuthForm, AuthPageShell } from "@/components/auth/auth-form";

export default function SignupPage() {
  return (
    <AuthPageShell>
      <AuthForm initialTab="signup" />
    </AuthPageShell>
  );
}
