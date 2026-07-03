"use client";

import { isSupportedLocale, LOCALE_COOKIE, LOCALE_COOKIE_OPTIONS } from "@/lib/locale-config";

export function setUserLocale(locale: string) {
  if (!isSupportedLocale(locale)) {
    return;
  }

  document.cookie = `${LOCALE_COOKIE}=${locale};path=${LOCALE_COOKIE_OPTIONS.path};max-age=${LOCALE_COOKIE_OPTIONS.maxAge};samesite=${LOCALE_COOKIE_OPTIONS.sameSite}`;
}
