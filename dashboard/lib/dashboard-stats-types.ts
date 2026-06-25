export type DashboardStatRow = {
  id: string;
  label: string;
  value: number | string;
  href?: string | null;
};

export type DashboardStatGroup = {
  id: string;
  title: string;
  description?: string | null;
  href?: string | null;
  rows: DashboardStatRow[];
};

export type DashboardStats = {
  groups: DashboardStatGroup[];
};
