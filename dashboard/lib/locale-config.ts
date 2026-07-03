import { routing, type Locale } from "@/i18n/routing";

export const LOCALE_COOKIE = "NEXT_LOCALE";

/** Header next-intl reads during SSR; must match middleware. */
export const LOCALE_HEADER = "X-NEXT-INTL-LOCALE";

export const LOCALE_COOKIE_OPTIONS = {
  path: "/",
  maxAge: 60 * 60 * 24 * 365,
  sameSite: "lax" as const,
};

export function isSupportedLocale(locale: string): locale is Locale {
  return routing.locales.includes(locale as Locale);
}

export function resolveLocaleFromAcceptLanguage(
  acceptLanguage: string | null | undefined,
): Locale {
  if (!acceptLanguage) {
    return routing.defaultLocale;
  }

  const preferred = acceptLanguage
    .split(",")
    .map((entry) => entry.split(";")[0]?.trim().split("-")[0] ?? "")
    .find(isSupportedLocale);

  return preferred ?? routing.defaultLocale;
}

export function resolveLocale(
  cookieLocale: string | null | undefined,
  acceptLanguage: string | null | undefined,
): Locale {
  if (cookieLocale && isSupportedLocale(cookieLocale)) {
    return cookieLocale;
  }

  return resolveLocaleFromAcceptLanguage(acceptLanguage);
}
