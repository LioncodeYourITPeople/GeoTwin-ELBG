import { getLocale } from "next-intl/server";

import { UserManualsIndex } from "@/components/help/user-manuals-panel";
import { listUserManuals, readUserManual, stripLeadingHeading } from "@/lib/user-manuals";

export default async function HelpPage() {
  const locale = await getLocale();
  const manuals = await listUserManuals(locale);
  const overview = await readUserManual("readme", locale);

  return (
    <UserManualsIndex
      manuals={manuals}
      overviewContent={stripLeadingHeading(overview.content)}
    />
  );
}
