import { Leaf, Map, Sparkles } from "lucide-react";

import { LogoutButton } from "@/components/dashboard/logout-button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import type { AuthUser } from "@/lib/session";

type DashboardShellProps = {
  user: AuthUser;
};

const serviceCards = [
  {
    title: "Environmental risk forecast",
    description:
      "48–72 hour air quality and health risk predictions powered by LSTM models.",
    icon: Sparkles,
  },
  {
    title: "Policy scenario explorer",
    description:
      "Run what-if scenarios and compare projected outcomes before decisions.",
    icon: Map,
  },
  {
    title: "Community indicators",
    description:
      "Monitor sensors, satellite feeds, and official EU environmental datasets.",
    icon: Leaf,
  },
];

export function DashboardShell({ user }: DashboardShellProps) {
  const displayName =
    user.name ?? user.username ?? user.email ?? "GeoTwin user";

  return (
    <div className="flex min-h-full flex-1 flex-col bg-muted/20">
      <header className="border-b bg-background/80 backdrop-blur">
        <div className="mx-auto flex h-16 w-full max-w-6xl items-center justify-between px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex size-9 items-center justify-center rounded-lg bg-primary text-sm font-semibold text-primary-foreground">
              GT
            </div>
            <div>
              <p className="font-medium leading-none">GeoTwin</p>
              <p className="text-sm text-muted-foreground">
                Local Digital Twin
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <div className="hidden text-right sm:block">
              <p className="text-sm font-medium">{displayName}</p>
              {user.email ? (
                <p className="text-xs text-muted-foreground">{user.email}</p>
              ) : null}
            </div>
            <LogoutButton />
          </div>
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col gap-8 px-4 py-8 sm:px-6">
        <section className="space-y-2">
          <h1 className="text-3xl font-semibold tracking-tight">
            Welcome back, {displayName.split(" ")[0]}
          </h1>
          <p className="max-w-2xl text-muted-foreground">
            Your dashboard for environmental monitoring, predictive alerts, and
            policy scenario analysis across pilot municipalities.
          </p>
        </section>

        <Separator />

        <section className="grid gap-4 md:grid-cols-3">
          {serviceCards.map((service) => (
            <Card key={service.title} className="border-border/70">
              <CardHeader>
                <div className="mb-2 flex size-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                  <service.icon className="size-5" />
                </div>
                <CardTitle>{service.title}</CardTitle>
                <CardDescription>{service.description}</CardDescription>
              </CardHeader>
              <CardContent>
                <p className="text-sm text-muted-foreground">Coming soon</p>
              </CardContent>
            </Card>
          ))}
        </section>
      </main>
    </div>
  );
}
