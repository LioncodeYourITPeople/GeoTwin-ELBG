"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { BookOpen, Home, Layers, LogIn, MapPinOff } from "lucide-react";
import { useTranslations } from "next-intl";

import { AppBrand } from "@/components/app-brand";
import { buttonVariants } from "@/components/ui/button-variants";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { cn } from "@/lib/utils";

type NotFoundViewProps = {
  isAuthenticated: boolean;
};

const quickLinks: Array<{
  href: string;
  label: string;
  icon: typeof Layers;
  tKey: string;
}> = [
  { href: "/map", label: "Layers map", icon: Layers, tKey: "layers_map" },
  { href: "/catalog", label: "Data catalog", icon: BookOpen, tKey: "data_catalog" },
];

export function NotFoundView({ isAuthenticated }: NotFoundViewProps) {
  const t = useTranslations("not_found");
  const tNav = useTranslations("nav");
  const pathname = usePathname();

  return (
    <div className="relative flex min-h-full flex-1 flex-col overflow-hidden bg-muted/25">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_15%_20%,color-mix(in_oklch,var(--chart-2)_18%,transparent),transparent_42%),radial-gradient(circle_at_85%_75%,color-mix(in_oklch,var(--chart-1)_16%,transparent),transparent_38%)]" />
      <div
        className="pointer-events-none absolute inset-0 opacity-[0.22] [background-image:linear-gradient(color-mix(in_oklch,var(--border)_70%,transparent)_1px,transparent_1px),linear-gradient(90deg,color-mix(in_oklch,var(--border)_70%,transparent)_1px,transparent_1px)] [background-size:56px_56px]"
        aria-hidden
      />
      <div
        className="pointer-events-none absolute inset-0 opacity-[0.12] [background-image:repeating-radial-gradient(circle_at_center,color-mix(in_oklch,var(--foreground)_35%,transparent)_0px,color-mix(in_oklch,var(--foreground)_35%,transparent)_1px,transparent_1px,transparent_28px)]"
        aria-hidden
      />

      <header className="relative z-10 border-b border-border/70 bg-background/80 px-4 py-4 backdrop-blur sm:px-6">
        <Link href={isAuthenticated ? "/" : "/login"} className="inline-block">
          <AppBrand size="sm" />
        </Link>
      </header>

      <main className="relative z-10 mx-auto flex w-full max-w-3xl flex-1 flex-col items-center justify-center px-4 py-12 sm:px-6">
        <div className="mb-8 flex size-16 items-center justify-center rounded-2xl border border-border/70 bg-background/80 text-primary shadow-sm backdrop-blur">
          <MapPinOff className="size-8" strokeWidth={1.5} />
        </div>

        <p className="font-mono text-sm tracking-widest text-muted-foreground uppercase">
          {t("error")}
        </p>
        <h1 className="mt-3 text-center text-3xl font-semibold tracking-tight sm:text-4xl">
          {t("title")}
        </h1>
        <p className="mt-3 max-w-xl text-center text-muted-foreground">
          {t("description")}
        </p>

        <Card className="mt-8 w-full max-w-md border-border/70 bg-background/85 backdrop-blur">
          <CardHeader className="pb-2">
            <CardTitle className="text-base">{t("requested_path")}</CardTitle>
            <CardDescription>
              {t("not_registered")}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <p className="break-all rounded-lg border border-border/60 bg-muted/30 px-3 py-2.5 font-mono text-foreground">
              {pathname || "—"}
            </p>
            <p className="text-xs text-muted-foreground">
              {t("hint")}
            </p>
          </CardContent>
        </Card>

        <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
          <Link
            href={isAuthenticated ? "/" : "/login"}
            className={cn(buttonVariants())}
          >
            {isAuthenticated ? (
              <>
                <Home className="size-4" />
                {t("back_to_dashboard")}
              </>
            ) : (
              <>
                <LogIn className="size-4" />
                {t("sign_in")}
              </>
            )}
          </Link>
          {isAuthenticated
            ? quickLinks.map((item) => (
                <Link
                  key={item.href}
                  href={item.href}
                  className={cn(buttonVariants({ variant: "outline" }))}
                >
                  <item.icon className="size-4" />
                  {item.tKey ? tNav(item.tKey) : item.label}
                </Link>
              ))
            : null}
        </div>
      </main>
    </div>
  );
}
