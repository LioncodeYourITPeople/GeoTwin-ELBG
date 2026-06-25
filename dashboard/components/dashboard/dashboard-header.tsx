import Link from "next/link";

import { LogoutButton } from "@/components/dashboard/logout-button";
import { cn } from "@/lib/utils";
import type { AuthUser } from "@/lib/session";

type NavItem = {
  href: string;
  label: string;
};

type DashboardHeaderProps = {
  user: AuthUser;
  activePath?: string;
};

const navItems: NavItem[] = [
  { href: "/", label: "Home" },
  { href: "/map", label: "Layers map" },
  { href: "/catalog", label: "Data catalog" },
  { href: "/ml", label: "ML jobs" },
  { href: "/mlops", label: "MLOps" },
  { href: "/health", label: "System health" },
  { href: "/tests", label: "API tests" },
  { href: "/flow-test", label: "NGSI-LD flow" },
];

export function DashboardHeader({ user, activePath = "/" }: DashboardHeaderProps) {
  const displayName =
    user.name ?? user.username ?? user.email ?? "GeoTwin user";

  return (
    <header className="border-b bg-background/80 backdrop-blur">
      <div className="mx-auto flex h-16 w-full max-w-7xl items-center justify-between gap-4 px-4 sm:px-6">
        <div className="flex min-w-0 items-center gap-6">
          <Link href="/" className="flex items-center gap-3">
            <div className="flex size-9 items-center justify-center rounded-lg bg-primary text-sm font-semibold text-primary-foreground">
              GT
            </div>
            <div>
              <p className="font-medium leading-none">GeoTwin</p>
              <p className="text-sm text-muted-foreground">
                Local Digital Twin
              </p>
            </div>
          </Link>

          <nav className="hidden items-center gap-1 sm:flex">
            {navItems.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "rounded-md px-3 py-1.5 text-sm transition-colors",
                  activePath === item.href
                    ? "bg-accent/50 font-medium text-foreground"
                    : "text-muted-foreground hover:bg-muted/60 hover:text-foreground",
                )}
              >
                {item.label}
              </Link>
            ))}
          </nav>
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
  );
}
