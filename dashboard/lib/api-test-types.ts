export type ApiTestRole = "authenticated" | "operator" | "admin";

export type ApiTestAction = {
  id: string;
  label: string;
  description?: string;
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE" | "HEAD";
  path: string;
  body?: string;
  contentType?: string;
  minRole: ApiTestRole;
  destructive?: boolean;
  slow?: boolean;
};

export type ApiTestSection = {
  id: string;
  title: string;
  description?: string;
  actions: ApiTestAction[];
};

export type ApiTestCategory = {
  id: string;
  href: string;
  title: string;
  description: string;
  icon: string;
  sections: ApiTestSection[];
};

export type ApiTestResult = {
  status: number;
  statusText: string;
  durationMs: number;
  body: string;
  contentType: string | null;
};
