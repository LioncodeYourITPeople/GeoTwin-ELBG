import { NextResponse } from "next/server";

import { checkPlatformHealth } from "@/lib/health";
import { getCurrentUser } from "@/lib/session";

export async function GET() {
  const user = await getCurrentUser();
  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const health = await checkPlatformHealth();
  return NextResponse.json(health);
}
