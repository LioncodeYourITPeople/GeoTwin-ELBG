import { notFound } from "next/navigation";

import { VulensPanel } from "@/components/vulens/vulens-panel";
import { probeHttp, vulensUrl } from "@/lib/sidecar-probe";

export default async function VulensPage() {
  if (!(await probeHttp(`${vulensUrl()}/v2/health/ready`))) {
    notFound();
  }

  return <VulensPanel />;
}
