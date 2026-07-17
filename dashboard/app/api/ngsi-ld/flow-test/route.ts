import { NextResponse } from "next/server";

import { backendJson } from "@/lib/backend";
import type { FlowTestReport } from "@/lib/ngsi-types";
import { userIsAdmin } from "@/lib/roles";
import { getCurrentUser } from "@/lib/session";

export async function POST() {
  const user = await getCurrentUser();
  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }
  if (!userIsAdmin(user.roles)) {
    return NextResponse.json({ error: "Forbidden" }, { status: 403 });
  }

  try {
    const report = await backendJson<FlowTestReport>("/api/ngsi-ld/flow-test", {
      method: "POST",
    });
    return NextResponse.json(report);
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "Flow test failed";
    return NextResponse.json({ error: message }, { status: 502 });
  }
}
