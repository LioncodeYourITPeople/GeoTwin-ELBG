import { notFound } from "next/navigation";
import { getLocale } from "next-intl/server";

import { UserManualPage } from "@/components/help/user-manuals-panel";
import { listUserManuals, readUserManual, stripLeadingHeading } from "@/lib/user-manuals";

type HelpManualPageProps = {
  params: Promise<{ slug: string }>;
};

export async function generateStaticParams() {
  try {
    const manuals = await listUserManuals("en");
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

  if (slug.toLowerCase() === "readme") {
    notFound();
  }

  try {
    const manual = await readUserManual(slug, locale);
    return (
      <UserManualPage
        title={manual.title}
        content={stripLeadingHeading(manual.content)}
        slug={manual.slug}
      />
    );
  } catch {
    notFound();
  }
}
