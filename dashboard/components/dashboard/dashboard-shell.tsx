"use client";

import { Leaf, Map, Sparkles } from "lucide-react";
import Link from "next/link";

import { DashboardHeader } from "@/components/dashboard/dashboard-header";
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
      <DashboardHeader user={user} activePath="/" />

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
          <Card className="border-border/70 md:col-span-3">
            <CardHeader>
              <CardTitle>Operations</CardTitle>
              <CardDescription>
                Monitor infrastructure and service connectivity
              </CardDescription>
            </CardHeader>
            <CardContent className="flex flex-wrap gap-x-4 gap-y-2 text-sm">
              <Link
                href="/health"
                className="font-medium text-primary underline-offset-4 hover:underline"
              >
                System health dashboard
              </Link>
              <Link
                href="/tests"
                className="font-medium text-primary underline-offset-4 hover:underline"
              >
                API test pages
              </Link>
              <Link
                href="/catalog"
                className="font-medium text-primary underline-offset-4 hover:underline"
              >
                Open data catalog
              </Link>
              <Link
                href="/map"
                className="font-medium text-primary underline-offset-4 hover:underline"
              >
                Environmental layers map
              </Link>
              <Link
                href="/flow-test"
                className="font-medium text-primary underline-offset-4 hover:underline"
              >
                NGSI-LD flow test
              </Link>
            </CardContent>
          </Card>
        </section>
      </main>
    </div>
  );
}
