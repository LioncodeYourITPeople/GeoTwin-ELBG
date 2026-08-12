import { getLocale } from "next-intl/server";

import { UserManualsIndex } from "@/components/help/user-manuals-panel";
import { getCurrentUser } from "@/lib/session";
import { listUserManuals, readUserManual, stripLeadingHeading } from "@/lib/user-manuals";

export default async function HelpPage() {
  const locale = await getLocale();
  const user = await getCurrentUser();
  const userRoles = user?.roles ?? [];
  const manuals = await listUserManuals(locale, userRoles);
  let overviewContent = "";

  try {
    const overview = await readUserManual("readme", locale);
    overviewContent = stripLeadingHeading(overview.content);
  } catch {
    overviewContent = "";
  }

  return (
    <UserManualsIndex
      manuals={manuals}
      overviewContent={overviewContent}
    />
  );
}
