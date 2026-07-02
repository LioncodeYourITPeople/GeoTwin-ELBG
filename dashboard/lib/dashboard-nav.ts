import type { LucideIcon } from "lucide-react";
import {
  Activity,
  BarChart3,
  BookOpen,
  BrainCircuit,
  ClipboardCheck,
  FlaskConical,
  GitBranch,
  Home,
  Layers,
  Map as MapIcon,
  Satellite,
} from "lucide-react";

export type DashboardNavMatch = "exact" | "prefix";

export type DashboardNavItem = {
  href: string;
  label: string;
  shortLabel?: string;
  icon: LucideIcon;
  match?: DashboardNavMatch;
  children?: DashboardNavItem[];
};

export type DashboardNavGroup = {
  id: string;
  label: string;
  items: DashboardNavItem[];
};

export const DASHBOARD_NAV_GROUPS: DashboardNavGroup[] = [
  {
    id: "overview",
    label: "Overview",
    items: [
      { href: "/", label: "Home", icon: Home, match: "exact" },
      {
        href: "/analytics",
        label: "Analytics & reports",
        shortLabel: "Analytics",
        icon: BarChart3,
      },
    ],
  },
  {
    id: "data",
    label: "Data",
    items: [
      { href: "/map", label: "Layers map", shortLabel: "Map", icon: Layers },
      {
        href: "/catalog",
        label: "Data catalog",
        shortLabel: "Catalog",
        icon: BookOpen,
      },
    ],
  },
  {
    id: "ml",
    label: "Machine learning",
    items: [
      { href: "/ml", label: "ML jobs", shortLabel: "Jobs", icon: BrainCircuit },
      { href: "/mlops", label: "MLOps", icon: GitBranch },
      {
        href: "/scenarios",
        label: "Scenarios",
        shortLabel: "What-if",
        icon: MapIcon,
        match: "exact",
        children: [
          {
            href: "/scenarios/sensitivity",
            label: "Sensitivity analysis",
            shortLabel: "Sensitivity",
            icon: BarChart3,
          },
        ],
      },
    ],
  },
  {
    id: "governance",
    label: "Governance",
    items: [
      {
        href: "/proposals",
        label: "Proposals",
        shortLabel: "Review",
        icon: ClipboardCheck,
      },
    ],
  },
  {
    id: "operations",
    label: "Operations",
    items: [
      {
        href: "/health",
        label: "System health",
        shortLabel: "Health",
        icon: Activity,
      },
      {
        href: "/tests",
        label: "API tests",
        shortLabel: "Tests",
        icon: FlaskConical,
      },
      {
        href: "/flow-test",
        label: "NGSI-LD flow",
        shortLabel: "Flow",
        icon: Satellite,
      },
    ],
  },
];

function flattenNavItems(items: DashboardNavItem[]): DashboardNavItem[] {
  return items.flatMap((item) => [
    item,
    ...(item.children ? flattenNavItems(item.children) : []),
  ]);
}

export const DASHBOARD_NAV_ITEMS = DASHBOARD_NAV_GROUPS.flatMap((group) =>
  flattenNavItems(group.items),
);

export function isDashboardNavActive(
  href: string,
  activePath: string,
  match: DashboardNavMatch = "prefix",
): boolean {
  if (href === "/") {
    return activePath === "/";
  }
  if (match === "exact") {
    return activePath === href;
  }
  return activePath === href || activePath.startsWith(`${href}/`);
}

export function isDashboardNavBranchActive(
  item: DashboardNavItem,
  activePath: string,
): boolean {
  if (isDashboardNavActive(item.href, activePath, item.match)) {
    return true;
  }
  return (
    item.children?.some((child) =>
      isDashboardNavActive(child.href, activePath, child.match),
    ) ?? false
  );
}

export function getDashboardNavLabel(
  item: DashboardNavItem,
  compact = false,
): string {
  if (compact && item.shortLabel) {
    return item.shortLabel;
  }
  return item.label;
}

export function getUserInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) {
    return "GT";
  }
  if (parts.length === 1) {
    return parts[0].slice(0, 2).toUpperCase();
  }
  return `${parts[0][0] ?? ""}${parts[parts.length - 1][0] ?? ""}`.toUpperCase();
}
