"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useTranslations } from "next-intl";
import {
  KeyRound,
  LoaderCircle,
  Plus,
  RefreshCw,
  Trash2,
  Users,
} from "lucide-react";

import { PageHeader } from "@/components/page-header";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  DEFAULT_GEOTWIN_ROLE,
  GEOTWIN_MANAGEABLE_ROLES,
  type GeotwinManageableRole,
} from "@/lib/geotwin-roles";
import { PILOT_LABELS, PILOT_REALMS, type PilotRealm } from "@/lib/pilots";
import { cn } from "@/lib/utils";
import type { AuthUser } from "@/lib/session";

type ManagedUser = {
  id: string;
  username: string;
  email: string;
  firstName: string;
  lastName: string;
  enabled: boolean;
  emailVerified: boolean;
  pilotCase: string | null;
  roles: GeotwinManageableRole[];
  createdTimestamp?: number;
};

type UsersPanelProps = {
  currentUser: AuthUser;
  initialRealm: PilotRealm;
};

type EditorMode = "create" | "edit" | "password" | null;

function roleLabelKey(role: GeotwinManageableRole): string {
  switch (role) {
    case "admin":
      return "role_admin";
    case "municipal-employee":
      return "role_municipal";
    case "researcher":
      return "role_researcher";
  }
}

async function readError(response: Response): Promise<string> {
  try {
    const payload = (await response.json()) as { error?: string };
    if (payload.error) {
      return payload.error;
    }
  } catch {
    /* ignore */
  }
  return response.statusText || "Request failed";
}

export function UsersPanel({ currentUser, initialRealm }: UsersPanelProps) {
  const t = useTranslations("users");
  const tc = useTranslations("common");

  const [realm, setRealm] = useState<PilotRealm>(initialRealm);
  const [users, setUsers] = useState<ManagedUser[]>([]);
  const [search, setSearch] = useState("");
  const [searchInput, setSearchInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [mode, setMode] = useState<EditorMode>(null);
  const [editing, setEditing] = useState<ManagedUser | null>(null);

  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [password, setPassword] = useState("");
  const [temporaryPassword, setTemporaryPassword] = useState(false);
  const [enabled, setEnabled] = useState(true);
  const [pilotCase, setPilotCase] = useState<PilotRealm>(initialRealm);
  const [roles, setRoles] = useState<GeotwinManageableRole[]>([
    DEFAULT_GEOTWIN_ROLE,
  ]);

  const resetForm = useCallback(() => {
    setEmail("");
    setUsername("");
    setFirstName("");
    setLastName("");
    setPassword("");
    setTemporaryPassword(false);
    setEnabled(true);
    setPilotCase(realm);
    setRoles([DEFAULT_GEOTWIN_ROLE]);
    setEditing(null);
    setMode(null);
  }, [realm]);

  const loadUsers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({ realm, max: "50" });
      if (search.trim()) {
        params.set("search", search.trim());
      }
      const response = await fetch(`/api/admin/users?${params}`, {
        cache: "no-store",
      });
      if (!response.ok) {
        throw new Error(await readError(response));
      }
      const payload = (await response.json()) as { users: ManagedUser[] };
      setUsers(payload.users);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("load_failed"));
    } finally {
      setLoading(false);
    }
  }, [realm, search, t]);

  useEffect(() => {
    // Intentional data fetch on mount / realm or search change; loadUsers()
    // manages its own loading state.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void loadUsers();
  }, [loadUsers]);

  function openCreate() {
    setMode("create");
    setEditing(null);
    setEmail("");
    setUsername("");
    setFirstName("");
    setLastName("");
    setPassword("");
    setTemporaryPassword(false);
    setEnabled(true);
    setPilotCase(realm);
    setRoles([DEFAULT_GEOTWIN_ROLE]);
    setSuccess(null);
    setError(null);
  }

  function openEdit(user: ManagedUser) {
    setMode("edit");
    setEditing(user);
    setEmail(user.email);
    setUsername(user.username);
    setFirstName(user.firstName);
    setLastName(user.lastName);
    setPassword("");
    setEnabled(user.enabled);
    setPilotCase(
      (PILOT_REALMS as readonly string[]).includes(user.pilotCase ?? "")
        ? (user.pilotCase as PilotRealm)
        : realm,
    );
    setRoles(user.roles.length > 0 ? [...user.roles] : []);
    setSuccess(null);
    setError(null);
  }

  function openPassword(user: ManagedUser) {
    setMode("password");
    setEditing(user);
    setPassword("");
    setTemporaryPassword(true);
    setSuccess(null);
    setError(null);
  }

  function toggleRole(role: GeotwinManageableRole) {
    setRoles((prev) =>
      prev.includes(role) ? prev.filter((r) => r !== role) : [...prev, role],
    );
  }

  async function submitCreate(event: FormEvent) {
    event.preventDefault();
    setBusyId("create");
    setError(null);
    setSuccess(null);
    try {
      const response = await fetch("/api/admin/users", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email,
          username: username || email,
          password,
          firstName,
          lastName,
          realm,
          enabled,
          roles,
          pilotCase,
        }),
      });
      if (!response.ok) {
        throw new Error(await readError(response));
      }
      setSuccess(t("create_success"));
      resetForm();
      await loadUsers();
    } catch (err) {
      setError(err instanceof Error ? err.message : t("save_failed"));
    } finally {
      setBusyId(null);
    }
  }

  async function submitEdit(event: FormEvent) {
    event.preventDefault();
    if (!editing) return;
    setBusyId(editing.id);
    setError(null);
    setSuccess(null);
    const nextRoles =
      editing.id === currentUser.sub && !roles.includes("admin")
        ? ([...roles, "admin"] as GeotwinManageableRole[])
        : roles;
    try {
      const response = await fetch(`/api/admin/users/${editing.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          realm,
          email,
          firstName,
          lastName,
          enabled: editing.id === currentUser.sub ? true : enabled,
          roles: nextRoles,
          pilotCase,
        }),
      });
      if (!response.ok) {
        throw new Error(await readError(response));
      }
      setSuccess(t("update_success"));
      resetForm();
      await loadUsers();
    } catch (err) {
      setError(err instanceof Error ? err.message : t("save_failed"));
    } finally {
      setBusyId(null);
    }
  }

  async function submitPassword(event: FormEvent) {
    event.preventDefault();
    if (!editing) return;
    setBusyId(editing.id);
    setError(null);
    setSuccess(null);
    try {
      const response = await fetch(`/api/admin/users/${editing.id}/password`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          realm,
          password,
          temporary: temporaryPassword,
        }),
      });
      if (!response.ok) {
        throw new Error(await readError(response));
      }
      setSuccess(t("password_success"));
      resetForm();
    } catch (err) {
      setError(err instanceof Error ? err.message : t("save_failed"));
    } finally {
      setBusyId(null);
    }
  }

  async function toggleEnabled(user: ManagedUser) {
    if (user.id === currentUser.sub && user.enabled) {
      setError(t("cannot_disable_self"));
      return;
    }
    setBusyId(user.id);
    setError(null);
    setSuccess(null);
    try {
      const response = await fetch(`/api/admin/users/${user.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ realm, enabled: !user.enabled }),
      });
      if (!response.ok) {
        throw new Error(await readError(response));
      }
      setSuccess(user.enabled ? t("disabled_success") : t("enabled_success"));
      await loadUsers();
    } catch (err) {
      setError(err instanceof Error ? err.message : t("save_failed"));
    } finally {
      setBusyId(null);
    }
  }

  async function deleteUser(user: ManagedUser) {
    if (user.id === currentUser.sub) {
      setError(t("cannot_delete_self"));
      return;
    }
    if (!window.confirm(t("delete_confirm", { username: user.username }))) {
      return;
    }
    setBusyId(user.id);
    setError(null);
    setSuccess(null);
    try {
      const response = await fetch(
        `/api/admin/users/${user.id}?realm=${encodeURIComponent(realm)}`,
        { method: "DELETE" },
      );
      if (!response.ok) {
        throw new Error(await readError(response));
      }
      setSuccess(t("delete_success"));
      if (editing?.id === user.id) {
        resetForm();
      }
      await loadUsers();
    } catch (err) {
      setError(err instanceof Error ? err.message : t("delete_failed"));
    } finally {
      setBusyId(null);
    }
  }

  const isSelf = editing?.id === currentUser.sub;

  return (
    <div className="space-y-6">
      <PageHeader
        icon={Users}
        title={t("page_title")}
        description={t("page_desc")}
        actions={
          <>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void loadUsers()}
              disabled={loading}
            >
              {loading ? (
                <LoaderCircle className="size-4 animate-spin" />
              ) : (
                <RefreshCw className="size-4" />
              )}
              {tc("refresh")}
            </Button>
            <Button type="button" size="sm" onClick={openCreate}>
              <Plus className="size-4" />
              {t("create_user")}
            </Button>
          </>
        }
      />

      {error ? (
        <Alert variant="destructive">
          <AlertTitle>{tc("error")}</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      {success ? (
        <Alert>
          <AlertTitle>{tc("success")}</AlertTitle>
          <AlertDescription>{success}</AlertDescription>
        </Alert>
      ) : null}

      <Tabs
        value={realm}
        onValueChange={(value) => {
          if (isPilotRealmValue(value)) {
            setRealm(value);
            resetForm();
            setSearch("");
            setSearchInput("");
          }
        }}
      >
        <TabsList>
          {PILOT_REALMS.map((pilot) => (
            <TabsTrigger key={pilot} value={pilot}>
              {PILOT_LABELS[pilot]}
            </TabsTrigger>
          ))}
        </TabsList>
        {PILOT_REALMS.map((pilot) => (
          <TabsContent key={pilot} value={pilot} className="space-y-4 pt-4">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
              <FormField id={`search-${pilot}`} label={tc("search")} className="flex-1">
                {(fieldProps) => (
                  <Input
                    {...fieldProps}
                    value={searchInput}
                    onChange={(event) => setSearchInput(event.target.value)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter") {
                        setSearch(searchInput);
                      }
                    }}
                    placeholder={t("search_placeholder")}
                  />
                )}
              </FormField>
              <Button
                type="button"
                variant="secondary"
                onClick={() => setSearch(searchInput)}
              >
                {tc("search")}
              </Button>
            </div>

            <Card>
              <CardHeader>
                <CardTitle>{t("users_list")}</CardTitle>
                <CardDescription>
                  {t("users_count", { count: users.length })}
                </CardDescription>
              </CardHeader>
              <CardContent className="overflow-x-auto">
                {loading && users.length === 0 ? (
                  <p className="flex items-center gap-2 text-sm text-muted-foreground">
                    <LoaderCircle className="size-4 animate-spin" />
                    {tc("loading")}
                  </p>
                ) : users.length === 0 ? (
                  <p className="text-sm text-muted-foreground">{t("no_users")}</p>
                ) : (
                  <table className="w-full min-w-[640px] text-left text-sm">
                    <thead>
                      <tr className="border-b border-border text-muted-foreground">
                        <th className="px-2 py-2 font-medium">{t("col_username")}</th>
                        <th className="px-2 py-2 font-medium">{t("col_email")}</th>
                        <th className="px-2 py-2 font-medium">{t("col_name")}</th>
                        <th className="px-2 py-2 font-medium">{t("col_roles")}</th>
                        <th className="px-2 py-2 font-medium">{t("col_status")}</th>
                        <th className="px-2 py-2 font-medium">{t("col_actions")}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {users.map((user) => {
                        const selfRow = user.id === currentUser.sub;
                        const rowBusy = busyId === user.id;
                        return (
                          <tr
                            key={user.id}
                            className={cn(
                              "border-b border-border/60",
                              editing?.id === user.id && "bg-muted/40",
                            )}
                          >
                            <td className="px-2 py-2 font-medium">
                              {user.username}
                              {selfRow ? (
                                <span className="ml-1 text-xs text-muted-foreground">
                                  ({t("you")})
                                </span>
                              ) : null}
                            </td>
                            <td className="px-2 py-2">{user.email || "—"}</td>
                            <td className="px-2 py-2">
                              {[user.firstName, user.lastName]
                                .filter(Boolean)
                                .join(" ") || "—"}
                            </td>
                            <td className="px-2 py-2">
                              {user.roles.length > 0
                                ? user.roles
                                    .map((role) => t(roleLabelKey(role)))
                                    .join(", ")
                                : "—"}
                            </td>
                            <td className="px-2 py-2">
                              <span
                                className={cn(
                                  "inline-flex rounded-md px-2 py-0.5 text-xs font-medium",
                                  user.enabled
                                    ? "bg-emerald-500/15 text-emerald-800 dark:text-emerald-300"
                                    : "bg-slate-500/15 text-slate-700 dark:text-slate-300",
                                )}
                              >
                                {user.enabled ? t("status_enabled") : t("status_disabled")}
                              </span>
                            </td>
                            <td className="px-2 py-2">
                              <div className="flex flex-wrap gap-1">
                                <Button
                                  type="button"
                                  variant="outline"
                                  size="sm"
                                  disabled={rowBusy}
                                  onClick={() => openEdit(user)}
                                >
                                  {t("edit")}
                                </Button>
                                <Button
                                  type="button"
                                  variant="outline"
                                  size="sm"
                                  disabled={rowBusy}
                                  onClick={() => openPassword(user)}
                                >
                                  <KeyRound className="size-3.5" />
                                  {t("reset_password")}
                                </Button>
                                <Button
                                  type="button"
                                  variant="outline"
                                  size="sm"
                                  disabled={rowBusy || (selfRow && user.enabled)}
                                  onClick={() => void toggleEnabled(user)}
                                >
                                  {user.enabled ? t("disable") : t("enable")}
                                </Button>
                                <Button
                                  type="button"
                                  variant="destructive"
                                  size="sm"
                                  disabled={rowBusy || selfRow}
                                  onClick={() => void deleteUser(user)}
                                >
                                  <Trash2 className="size-3.5" />
                                  {tc("delete")}
                                </Button>
                              </div>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                )}
              </CardContent>
            </Card>
          </TabsContent>
        ))}
      </Tabs>

      {mode === "create" ? (
        <Card>
          <CardHeader>
            <CardTitle>{t("create_title")}</CardTitle>
            <CardDescription>{t("create_desc")}</CardDescription>
          </CardHeader>
          <CardContent>
            <form className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => void submitCreate(e)}>
              <FormField id="create-email" label={t("field_email")} required>
                {(fieldProps) => (
                  <Input
                    {...fieldProps}
                    type="email"
                    required
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                  />
                )}
              </FormField>
              <FormField id="create-username" label={t("field_username")}>
                {(fieldProps) => (
                  <Input
                    {...fieldProps}
                    value={username}
                    onChange={(event) => setUsername(event.target.value)}
                    placeholder={t("username_placeholder")}
                  />
                )}
              </FormField>
              <FormField id="create-first" label={t("field_first_name")}>
                {(fieldProps) => (
                  <Input
                    {...fieldProps}
                    value={firstName}
                    onChange={(event) => setFirstName(event.target.value)}
                  />
                )}
              </FormField>
              <FormField id="create-last" label={t("field_last_name")}>
                {(fieldProps) => (
                  <Input
                    {...fieldProps}
                    value={lastName}
                    onChange={(event) => setLastName(event.target.value)}
                  />
                )}
              </FormField>
              <FormField id="create-password" label={t("field_password")} required>
                {(fieldProps) => (
                  <Input
                    {...fieldProps}
                    type="password"
                    required
                    minLength={8}
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                  />
                )}
              </FormField>
              <FormField id="create-pilot" label={t("field_pilot")}>
                {(fieldProps) => (
                  <select
                    {...fieldProps}
                    value={pilotCase}
                    onChange={(event) =>
                      setPilotCase(event.target.value as PilotRealm)
                    }
                    className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                  >
                    {PILOT_REALMS.map((pilot) => (
                      <option key={pilot} value={pilot}>
                        {PILOT_LABELS[pilot]}
                      </option>
                    ))}
                  </select>
                )}
              </FormField>
              <div className="sm:col-span-2 space-y-2">
                <Label>{t("field_roles")}</Label>
                <div className="flex flex-wrap gap-3">
                  {GEOTWIN_MANAGEABLE_ROLES.map((role) => (
                    <label key={role} className="flex items-center gap-2 text-sm">
                      <input
                        type="checkbox"
                        checked={roles.includes(role)}
                        onChange={() => toggleRole(role)}
                      />
                      {t(roleLabelKey(role))}
                    </label>
                  ))}
                </div>
              </div>
              <label className="flex items-center gap-2 text-sm sm:col-span-2">
                <input
                  type="checkbox"
                  checked={enabled}
                  onChange={(event) => setEnabled(event.target.checked)}
                />
                {t("field_enabled")}
              </label>
              <div className="flex gap-2 sm:col-span-2">
                <Button type="submit" disabled={busyId === "create"}>
                  {busyId === "create" ? (
                    <LoaderCircle className="size-4 animate-spin" />
                  ) : null}
                  {t("create_user")}
                </Button>
                <Button type="button" variant="outline" onClick={resetForm}>
                  {tc("cancel")}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      ) : null}

      {mode === "edit" && editing ? (
        <Card>
          <CardHeader>
            <CardTitle>{t("edit_title", { username: editing.username })}</CardTitle>
            <CardDescription>{t("edit_desc")}</CardDescription>
          </CardHeader>
          <CardContent>
            <form className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => void submitEdit(e)}>
              <FormField id="edit-email" label={t("field_email")} required>
                {(fieldProps) => (
                  <Input
                    {...fieldProps}
                    type="email"
                    required
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                  />
                )}
              </FormField>
              <FormField id="edit-username" label={t("field_username")}>
                {(fieldProps) => (
                  <Input {...fieldProps} value={username} disabled />
                )}
              </FormField>
              <FormField id="edit-first" label={t("field_first_name")}>
                {(fieldProps) => (
                  <Input
                    {...fieldProps}
                    value={firstName}
                    onChange={(event) => setFirstName(event.target.value)}
                  />
                )}
              </FormField>
              <FormField id="edit-last" label={t("field_last_name")}>
                {(fieldProps) => (
                  <Input
                    {...fieldProps}
                    value={lastName}
                    onChange={(event) => setLastName(event.target.value)}
                  />
                )}
              </FormField>
              <FormField id="edit-pilot" label={t("field_pilot")}>
                {(fieldProps) => (
                  <select
                    {...fieldProps}
                    value={pilotCase}
                    onChange={(event) =>
                      setPilotCase(event.target.value as PilotRealm)
                    }
                    className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                  >
                    {PILOT_REALMS.map((pilot) => (
                      <option key={pilot} value={pilot}>
                        {PILOT_LABELS[pilot]}
                      </option>
                    ))}
                  </select>
                )}
              </FormField>
              <div className="sm:col-span-2 space-y-2">
                <Label>{t("field_roles")}</Label>
                <div className="flex flex-wrap gap-3">
                  {GEOTWIN_MANAGEABLE_ROLES.map((role) => (
                    <label key={role} className="flex items-center gap-2 text-sm">
                      <input
                        type="checkbox"
                        checked={roles.includes(role)}
                        onChange={() => {
                          if (isSelf && role === "admin" && roles.includes("admin")) {
                            return;
                          }
                          toggleRole(role);
                        }}
                      />
                      {t(roleLabelKey(role))}
                    </label>
                  ))}
                </div>
                {isSelf ? (
                  <p className="text-xs text-muted-foreground">{t("self_admin_note")}</p>
                ) : null}
              </div>
              <label className="flex items-center gap-2 text-sm sm:col-span-2">
                <input
                  type="checkbox"
                  checked={enabled}
                  disabled={isSelf}
                  onChange={(event) => setEnabled(event.target.checked)}
                />
                {t("field_enabled")}
              </label>
              <div className="flex gap-2 sm:col-span-2">
                <Button type="submit" disabled={busyId === editing.id}>
                  {busyId === editing.id ? (
                    <LoaderCircle className="size-4 animate-spin" />
                  ) : null}
                  {tc("save")}
                </Button>
                <Button type="button" variant="outline" onClick={resetForm}>
                  {tc("cancel")}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      ) : null}

      {mode === "password" && editing ? (
        <Card>
          <CardHeader>
            <CardTitle>
              {t("password_title", { username: editing.username })}
            </CardTitle>
            <CardDescription>{t("password_desc")}</CardDescription>
          </CardHeader>
          <CardContent>
            <form className="grid max-w-md gap-4" onSubmit={(e) => void submitPassword(e)}>
              <FormField id="reset-password" label={t("field_password")} required>
                {(fieldProps) => (
                  <Input
                    {...fieldProps}
                    type="password"
                    required
                    minLength={8}
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                  />
                )}
              </FormField>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={temporaryPassword}
                  onChange={(event) => setTemporaryPassword(event.target.checked)}
                />
                {t("field_temporary_password")}
              </label>
              <div className="flex gap-2">
                <Button type="submit" disabled={busyId === editing.id}>
                  {busyId === editing.id ? (
                    <LoaderCircle className="size-4 animate-spin" />
                  ) : null}
                  {t("reset_password")}
                </Button>
                <Button type="button" variant="outline" onClick={resetForm}>
                  {tc("cancel")}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}

function isPilotRealmValue(value: string): value is PilotRealm {
  return (PILOT_REALMS as readonly string[]).includes(value);
}
