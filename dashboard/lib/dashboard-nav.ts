import type { LucideIcon } from "lucide-react";
import {
  Activity,
  BarChart3,
  BookOpen,
  Boxes,
  Building2,
  BrainCircuit,
  ClipboardCheck,
  Database,
  GitBranch,
  HelpCircle,
  Home,
  Layers,
  ListTodo,
  Map as MapIcon,
  ScrollText,
  Share2,
  ShieldCheck,
  TriangleAlert,
  MessagesSquare,
  ScanSearch,
  Users,
  Wrench,
} from "lucide-react";

export type DashboardNavMatch = "exact" | "prefix";

export type DashboardNavMinRole = "admin" | "operator";

export type DashboardNavItem = {
  href: string;
  label: string;
  shortLabel?: string;
  icon: LucideIcon;
  match?: DashboardNavMatch;
  children?: DashboardNavItem[];
  tKey?: string;
  tShortKey?: string;
  /** When set, item is hidden unless the user has this role. */
  minRole?: DashboardNavMinRole;
};

export type DashboardNavGroup = {
  id: string;
  label: string;
  items: DashboardNavItem[];
  tKey?: string;
};

export const DASHBOARD_NAV_GROUPS: DashboardNavGroup[] = [
  {
    id: "overview",
    label: "Overview",
    tKey: "overview",
    items: [
      { href: "/", label: "Home", icon: Home, match: "exact", tKey: "home" },
      {
        href: "/analytics",
        label: "Analytics & reports",
        shortLabel: "Analytics",
        icon: BarChart3,
        tKey: "analytics_reports",
        tShortKey: "analytics",
      },
    ],
  },
  {
    id: "data",
    label: "Data",
    tKey: "data",
    items: [
      {
        href: "/map",
        label: "Layers map",
        shortLabel: "Map",
        icon: Layers,
        tKey: "layers_map",
        tShortKey: "map",
      },
      {
        href: "/catalog",
        label: "Data catalog",
        shortLabel: "Catalog",
        icon: BookOpen,
        tKey: "data_catalog",
        tShortKey: "catalog",
      },
      {
        href: "/data-modeller",
        label: "Data Modeller",
        shortLabel: "Modeller",
        icon: Boxes,
        tKey: "data_modeller",
        tShortKey: "data_modeller_short",
      },
      {
        href: "/observations",
        label: "Collected data",
        shortLabel: "Data",
        icon: Database,
        tKey: "collected_data",
        tShortKey: "collected_data_short",
      },
      {
        href: "/facilities",
        label: "Facilities",
        shortLabel: "Facilities",
        icon: Building2,
        tKey: "facilities",
        tShortKey: "facilities_short",
        minRole: "operator",
      },
    ],
  },
  {
    id: "ml",
    label: "Machine learning",
    tKey: "machine_learning",
    items: [
      {
        href: "/ml",
        label: "ML jobs",
        shortLabel: "Jobs",
        icon: BrainCircuit,
        tKey: "ml_jobs",
        tShortKey: "jobs",
      },
      {
        href: "/mlops",
        label: "MLOps",
        icon: GitBranch,
        tKey: "mlops",
      },
      {
        href: "/scenarios",
        label: "Scenarios",
        shortLabel: "What-if",
        icon: MapIcon,
        match: "exact",
        tKey: "scenarios",
        tShortKey: "what_if",
        children: [
          {
            href: "/scenarios/sensitivity",
            label: "Sensitivity analysis",
            shortLabel: "Sensitivity",
            icon: BarChart3,
            tKey: "sensitivity_analysis",
            tShortKey: "sensitivity",
          },
        ],
      },
      {
        href: "/vulens",
        label: "VuLens",
        shortLabel: "VuLens",
        icon: ScanSearch,
        tKey: "vulens",
        tShortKey: "vulens_short",
      },
    ],
  },
  {
    id: "governance",
    label: "Governance",
    tKey: "governance",
    items: [
      {
        href: "/participate",
        label: "Participate",
        shortLabel: "Participate",
        icon: MessagesSquare,
        tKey: "participate",
        tShortKey: "participate_short",
      },
      {
        href: "/proposals",
        label: "Proposals",
        shortLabel: "Review",
        icon: ClipboardCheck,
        tKey: "proposals",
        tShortKey: "review",
      },
      {
        href: "/alerts",
        label: "Alerts",
        shortLabel: "Alerts",
        icon: TriangleAlert,
        tKey: "alerts",
        tShortKey: "alerts",
      },
      {
        href: "/sharing",
        label: "Data sharing",
        shortLabel: "Sharing",
        icon: Share2,
        tKey: "data_sharing",
        tShortKey: "sharing",
      },
      {
        href: "/audit",
        label: "Audit log",
        shortLabel: "Audit",
        icon: ScrollText,
        tKey: "audit_log",
        tShortKey: "audit",
        minRole: "admin",
      },
    ],
  },
  {
    id: "operations",
    label: "Operations",
    tKey: "operations",
    items: [
      {
        href: "/health",
        label: "System health",
        shortLabel: "Health",
        icon: Activity,
        tKey: "system_health",
        tShortKey: "health",
      },
      {
        href: "/jobs",
        label: "Job queue",
        shortLabel: "Queue",
        icon: ListTodo,
        tKey: "job_queue",
        tShortKey: "queue",
        minRole: "admin",
      },
      {
        href: "/tools",
        label: "Operator tools",
        shortLabel: "Tools",
        icon: Wrench,
        tKey: "operator_tools",
        tShortKey: "tools",
        minRole: "admin",
      },
      {
        href: "/users",
        label: "Users",
        icon: Users,
        tKey: "users",
        minRole: "admin",
      },
    ],
  },
  {
    id: "account",
    label: "Account",
    tKey: "account",
    items: [
      {
        href: "/my-data",
        label: "My data",
        shortLabel: "My data",
        icon: ShieldCheck,
        match: "exact",
        tKey: "my_data",
        tShortKey: "my_data",
      },
    ],
  },
  {
    id: "help",
    label: "Help",
    tKey: "help",
    items: [
      {
        href: "/help",
        label: "User guides",
        shortLabel: "Guides",
        icon: HelpCircle,
        match: "prefix",
        tKey: "user_guides",
        tShortKey: "guides",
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

function navItemAllowed(item: DashboardNavItem, roles: string[]): boolean {
  if (!item.minRole) {
    return true;
  }
  if (item.minRole === "admin") {
    return roles.includes("admin");
  }
  if (item.minRole === "operator") {
    return roles.includes("admin") || roles.includes("municipal-employee");
  }
  return true;
}

export function filterDashboardNavGroups(
  groups: DashboardNavGroup[],
  roles: string[],
  hiddenHrefs: readonly string[] = [],
): DashboardNavGroup[] {
  const hidden = new Set(hiddenHrefs);
  const visible = (item: DashboardNavItem) =>
    !hidden.has(item.href) && navItemAllowed(item, roles);

  return groups
    .map((group) => ({
      ...group,
      items: group.items
        .map((item) => {
          if (!visible(item)) {
            return null;
          }
          if (!item.children?.length) {
            return item;
          }
          const children = item.children.filter(visible);
          return { ...item, children };
        })
        .filter((item): item is DashboardNavItem => item != null),
    }))
    .filter((group) => group.items.length > 0);
}
