"use client";

import Link from "next/link";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { ArrowLeft, LoaderCircle, Share2 } from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { buttonVariants } from "@/components/ui/button-variants";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { SHARE_STATUS_LABELS, type ShareRequest } from "@/lib/sharing-types";
import { cn } from "@/lib/utils";

type SharingReviewPanelProps = {
  request: ShareRequest;
  userRoles: string[];
};

export function SharingReviewPanel({ request }: SharingReviewPanelProps) {
  const t = useTranslations("sharing");
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [rationale, setRationale] = useState("");

  async function decide(action: "approve" | "reject") {
    setLoading(true);
    setError(null);
    try {
      const response = await fetch(
        `/api/backend/api/sharing/requests/${encodeURIComponent(request.request_id)}/decide`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ action, rationale: rationale || null }),
        },
      );
      if (!response.ok) {
        throw new Error(await response.text());
      }
      router.push("/sharing");
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : t("decide_failed"));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader title={t("review_title")} description={request.dataset_id} icon={Share2} />
      <Link href="/sharing" className={cn(buttonVariants({ variant: "ghost", size: "sm" }))}>
        <ArrowLeft className="mr-2 h-4 w-4" />
        {t("back_to_sharing")}
      </Link>

      {error ? (
        <Alert variant="destructive">
          <AlertTitle>{t("decide_failed")}</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>{SHARE_STATUS_LABELS[request.status] ?? request.status}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4 text-sm">
          <p>
            <span className="text-muted-foreground">{t("provider")}:</span> {request.provider_pilot}
          </p>
          <p>
            <span className="text-muted-foreground">{t("consumer")}:</span> {request.consumer_pilot}
          </p>
          <p>
            <span className="text-muted-foreground">{t("purpose")}:</span> {request.purpose}
          </p>
          <p>
            <span className="text-muted-foreground">{t("policy")}:</span> {request.policy_id}
          </p>
          <label className="block space-y-1">
            <span className="text-muted-foreground">{t("rationale")}</span>
            <textarea
              className="min-h-24 w-full rounded-md border bg-background px-3 py-2"
              value={rationale}
              onChange={(event) => setRationale(event.target.value)}
            />
          </label>
          {request.status === "pending" ? (
            <div className="flex flex-wrap gap-2">
              <Button disabled={loading} onClick={() => void decide("approve")}>
                {loading ? <LoaderCircle className="mr-2 h-4 w-4 animate-spin" /> : null}
                {t("approve")}
              </Button>
              <Button variant="outline" disabled={loading} onClick={() => void decide("reject")}>
                {t("reject")}
              </Button>
            </div>
          ) : null}
        </CardContent>
      </Card>
    </div>
  );
}
