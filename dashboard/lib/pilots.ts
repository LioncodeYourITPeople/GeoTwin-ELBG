/** Pilot Keycloak realms shared by the dashboard auth UI. */

export const PILOT_REALMS = ["nestos", "sandanski"] as const;

export type PilotRealm = (typeof PILOT_REALMS)[number];

export const PILOT_LABELS: Record<PilotRealm, string> = {
  nestos: "Nestos",
  sandanski: "Sandanski",
};

export function parsePilotRealms(raw: string | undefined): PilotRealm[] {
  if (!raw?.trim()) {
    return [...PILOT_REALMS];
  }
  const allowed = new Set<string>(PILOT_REALMS);
  const parsed = raw
    .split(",")
    .map((part) => part.trim().toLowerCase())
    .filter((part): part is PilotRealm => allowed.has(part));
  return parsed.length > 0 ? parsed : [...PILOT_REALMS];
}

export function isPilotRealm(value: string | null | undefined): value is PilotRealm {
  return (
    typeof value === "string" &&
    (PILOT_REALMS as readonly string[]).includes(value.trim().toLowerCase())
  );
}

export function normalizePilotRealm(
  value: string | null | undefined,
  fallback: PilotRealm = "nestos",
): PilotRealm {
  if (isPilotRealm(value)) {
    return value.trim().toLowerCase() as PilotRealm;
  }
  return fallback;
}

export function municipalityLabel(pilotCase: string | null | undefined): string {
  if (!pilotCase) {
    return "—";
  }
  const key = pilotCase.trim().toLowerCase();
  if (isPilotRealm(key)) {
    return PILOT_LABELS[key];
  }
  return pilotCase;
}
