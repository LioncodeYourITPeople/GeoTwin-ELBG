"use client";

import Link from "next/link";
import {
  BrainCircuit,
  Database,
  FlaskConical,
  FolderOpen,
  Layers,
  Satellite,
  User,
  Workflow,
} from "lucide-react";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { API_TEST_CATEGORIES } from "@/lib/api-test-presets";

const icons = {
  user: User,
  satellite: Satellite,
  folder: FolderOpen,
  workflow: Workflow,
  database: Database,
  layers: Layers,
  brain: BrainCircuit,
} as const;

export function ApiTestHub() {
  return (
    <div className="space-y-6">
      <section className="space-y-2">
        <div className="flex items-center gap-2">
          <FlaskConical className="size-5 text-primary" />
          <h1 className="text-3xl font-semibold tracking-tight">API tests</h1>
        </div>
        <p className="max-w-3xl text-muted-foreground">
          Exercise REST API endpoints through the authenticated dashboard proxy.
          Presets mirror backend routes for NGSI-LD, Garage, pipelines, external
          sources, and platform integrations.
        </p>
      </section>

      <div className="grid gap-4 md:grid-cols-2">
        {API_TEST_CATEGORIES.map((category) => {
          const Icon = icons[category.icon as keyof typeof icons] ?? FlaskConical;
          const actionCount = category.sections.reduce(
            (total, section) => total + section.actions.length,
            0,
          );

          return (
            <Link key={category.id} href={category.href} className="block">
              <Card className="h-full border-border/70 transition-colors hover:border-primary/30 hover:bg-muted/20">
                <CardHeader>
                  <div className="mb-2 flex size-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                    <Icon className="size-5" />
                  </div>
                  <CardTitle>{category.title}</CardTitle>
                  <CardDescription>{category.description}</CardDescription>
                </CardHeader>
                <CardContent>
                  <p className="text-sm text-muted-foreground">
                    {actionCount} preset action{actionCount === 1 ? "" : "s"}
                  </p>
                </CardContent>
              </Card>
            </Link>
          );
        })}
      </div>

      <Card className="border-border/70">
        <CardHeader>
          <CardTitle>Related dashboards</CardTitle>
          <CardDescription>
            Existing operational views that complement these API tests
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-4 text-sm">
          <Link
            href="/health"
            className="font-medium text-primary underline-offset-4 hover:underline"
          >
            System health
          </Link>
          <Link
            href="/ml"
            className="font-medium text-primary underline-offset-4 hover:underline"
          >
            ML jobs dashboard
          </Link>
          <Link
            href="/mlops"
            className="font-medium text-primary underline-offset-4 hover:underline"
          >
            MLOps registry
          </Link>
          <Link
            href="/flow-test"
            className="font-medium text-primary underline-offset-4 hover:underline"
          >
            NGSI-LD flow test
          </Link>
        </CardContent>
      </Card>
    </div>
  );
}
