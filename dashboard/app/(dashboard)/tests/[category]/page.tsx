import { notFound } from "next/navigation";

import { ApiTestPanel } from "@/components/api-test/api-test-panel";
import { getApiTestCategory } from "@/lib/api-test-presets";
import { requireAdminUser } from "@/lib/require-admin";

type CategoryPageProps = {
  params: Promise<{ category: string }>;
};

export default async function ApiTestCategoryPage({ params }: CategoryPageProps) {
  const user = await requireAdminUser();
  const { category: categoryId } = await params;
  const category = getApiTestCategory(categoryId);

  if (!category) {
    notFound();
  }

  return <ApiTestPanel category={category} userRoles={user.roles} />;
}
