export const RESTORE_PHRASES = {
  postgres: "RESTORE GEOTWIN DB",
  "scorpio-db": "RESTORE SCORPIO DB",
  garage: "RESTORE GARAGE",
} as const;

export type BackupKind = "geotwin" | "scorpio" | "garage";
export type BackupTarget = BackupKind | "all";
export type RestoreService = keyof typeof RESTORE_PHRASES;

export type BackupFileItem = {
  id: string;
  kind: BackupKind;
  size_bytes: number;
  modified_at: string;
};

export type BackupInventory = {
  items: BackupFileItem[];
  backups_root_display: string;
};

export type BackupEnqueueResponse = {
  job_id: number;
  task: string;
  action?: string;
};

export async function fetchBackups(): Promise<BackupInventory> {
  const response = await fetch("/api/backend/api/platform/backups", {
    cache: "no-store",
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Backup list failed (${response.status})`);
  }
  return (await response.json()) as BackupInventory;
}

export async function enqueueBackupRun(
  target: BackupTarget,
): Promise<BackupEnqueueResponse> {
  const response = await fetch("/api/backend/api/platform/backups/run", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ target }),
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Backup run failed (${response.status})`);
  }
  return (await response.json()) as BackupEnqueueResponse;
}

export async function enqueueBackupRestore(
  backupId: string,
  service: RestoreService,
  phrase: string,
): Promise<BackupEnqueueResponse> {
  const response = await fetch("/api/backend/api/platform/backups/restore", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      backup_id: backupId,
      service,
      confirm: true,
      phrase,
    }),
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Restore failed (${response.status})`);
  }
  return (await response.json()) as BackupEnqueueResponse;
}

export function restoreServiceForKind(kind: BackupKind): RestoreService {
  switch (kind) {
    case "geotwin":
      return "postgres";
    case "scorpio":
      return "scorpio-db";
    case "garage":
      return "garage";
  }
}