import { notFound, redirect } from "next/navigation";

import { ApiTestPanel } from "@/components/api-test/api-test-panel";
import { DashboardHeader } from "@/components/dashboard/dashboard-header";
import { getApiTestCategory } from "@/lib/api-test-presets";
import { getCurrentUser } from "@/lib/session";

type CategoryPageProps = {
  params: Promise<{ category: string }>;
};

export default async function ApiTestCategoryPage({ params }: CategoryPageProps) {
  const { category: categoryId } = await params;
  const user = await getCurrentUser();

  if (!user) {
    redirect(`/login?next=/tests/${categoryId}`);
  }

  const category = getApiTestCategory(categoryId);
  if (!category) {
    notFound();
  }

  return (
    <div className="flex min-h-full flex-1 flex-col bg-muted/20">
      <DashboardHeader user={user} activePath="/tests" />
      <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col px-4 py-8 sm:px-6">
        <ApiTestPanel category={category} userRoles={user.roles} />
      </main>
    </div>
  );
}
