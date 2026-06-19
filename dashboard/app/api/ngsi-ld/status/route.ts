import { NextResponse } from "next/server";

import { backendJson } from "@/lib/backend";
import type {
  HistorizationStatus,
  ObservationHistoryResponse,
} from "@/lib/ngsi-types";
import { getCurrentUser } from "@/lib/session";

export async function GET(request: Request) {
  const user = await getCurrentUser();
  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const { searchParams } = new URL(request.url);
  const view = searchParams.get("view");

  try {
    if (view === "historization") {
      const status = await backendJson<HistorizationStatus>(
        "/api/ngsi-ld/historization",
      );
      return NextResponse.json(status);
    }

    const entityType = searchParams.get("entity_type");
    const limit = searchParams.get("limit") ?? "10";
    const query = new URLSearchParams({ limit });
    if (entityType) {
      query.set("entity_type", entityType);
    }

    const history = await backendJson<ObservationHistoryResponse>(
      `/api/ngsi-ld/history?${query.toString()}`,
    );
    return NextResponse.json(history);
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "Could not load NGSI-LD data";
    return NextResponse.json({ error: message }, { status: 502 });
  }
}
