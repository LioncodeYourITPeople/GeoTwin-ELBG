import { cookies, headers } from "next/headers";
import { getRequestConfig } from "next-intl/server";

import {
  LOCALE_COOKIE,
  LOCALE_HEADER,
  isSupportedLocale,
  resolveLocale,
} from "@/lib/locale-config";

export default getRequestConfig(async () => {
  const headerStore = await headers();
  const cookieStore = await cookies();
  const headerLocale = headerStore.get(LOCALE_HEADER);
  const cookieLocale = cookieStore.get(LOCALE_COOKIE)?.value;
  const acceptLanguage = headerStore.get("accept-language");
  const locale =
    headerLocale && isSupportedLocale(headerLocale)
      ? headerLocale
      : resolveLocale(cookieLocale, acceptLanguage);

  return {
    locale,
    messages: (await import(`../messages/${locale}.json`)).default,
    timeZone: "Europe/Athens",
  };
});
