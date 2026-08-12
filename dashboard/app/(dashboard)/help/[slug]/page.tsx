import { notFound } from "next/navigation";
import { getLocale } from "next-intl/server";

import { UserManualPage } from "@/components/help/user-manuals-panel";
import { getCurrentUser } from "@/lib/session";
import {
  listUserManuals,
  readUserManual,
  stripLeadingHeading,
  userCanAccessManual,
} from "@/lib/user-manuals";

type HelpManualPageProps = {
  params: Promise<{ slug: string }>;
};

export async function generateStaticParams() {
  try {
    // Include role-gated manuals in the static param list; access is enforced at request time.
    const manuals = await listUserManuals("en", ["admin"]);
    return manuals
      .filter((manual) => manual.slug !== "readme")
      .map((manual) => ({ slug: manual.slug }));
  } catch {
    return [];
  }
}

export default async function HelpManualPage({ params }: HelpManualPageProps) {
  const { slug } = await params;
  const locale = await getLocale();
  const user = await getCurrentUser();
  const userRoles = user?.roles ?? [];

  if (slug.toLowerCase() === "readme") {
    notFound();
  }

  let manual;
  try {
    manual = await readUserManual(slug, locale);
  } catch {
    notFound();
  }

  if (!userCanAccessManual(manual, userRoles)) {
    notFound();
  }

  return (
    <UserManualPage
      title={manual.title}
      content={stripLeadingHeading(manual.content)}
      slug={manual.slug}
    />
  );
}
