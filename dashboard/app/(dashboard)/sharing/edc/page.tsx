import { redirect } from "next/navigation";

import { SharingEdcPanel } from "@/components/sharing/sharing-edc-panel";
import { backendJson } from "@/lib/backend";
import type { PlatformStatusResponse } from "@/lib/sharing-types";
import { getCurrentUser } from "@/lib/session";

export default async function SharingEdcPage() {
  const user = await getCurrentUser();
  if (!user) {
    redirect("/login");
  }

  const platformRes = await backendJson<PlatformStatusResponse>("/api/platform/status").catch(
    () => null,
  );

  return <SharingEdcPanel initialDataspace={platformRes?.dataspace ?? null} />;
}