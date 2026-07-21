import type { Metadata } from "next";
import { Fira_Code, Source_Sans_3, Syne } from "next/font/google";
import { cookies } from "next/headers";
import { NextIntlClientProvider } from "next-intl";
import { getLocale, getMessages, getTimeZone } from "next-intl/server";

import { AiDisclosureBanner } from "@/components/ai-disclosure-banner";
import { CookieConsentBanner } from "@/components/cookie-consent-banner";
import { SkipLink } from "@/components/skip-link";
import { ThemeScript } from "@/components/theme-script";
import { resolveThemeMode, themeModeToClass, THEME_COOKIE } from "@/lib/theme-config";
import { cn } from "@/lib/utils";
import "./globals.css";

/** Source Sans 3 includes Cyrillic (Bulgarian UI); Outfit does not expose a cyrillic subset. */
const sourceSans = Source_Sans_3({
  subsets: ["latin", "latin-ext", "cyrillic", "cyrillic-ext"],
  variable: "--font-sans",
});

const firaCode = Fira_Code({
  subsets: ["latin", "cyrillic", "cyrillic-ext"],
  variable: "--font-mono",
});

const syne = Syne({
  subsets: ["latin", "latin-ext"],
  weight: ["700", "800"],
  variable: "--font-brand",
});
export const metadata: Metadata = {
  title: "GeoTwin Dashboard",
  description: "Local Digital Twin for smart and sustainable communities",
};

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const locale = await getLocale();
  const messages = await getMessages();
  const timeZone = await getTimeZone();
  const theme = resolveThemeMode((await cookies()).get(THEME_COOKIE)?.value);
  const themeClass = themeModeToClass(theme);

  return (
    <html
      lang={locale}
      suppressHydrationWarning
      className={cn(
        `${sourceSans.variable} ${firaCode.variable} ${syne.variable} h-full antialiased`,
        themeClass,
      )}
    >
      <body className="min-h-full flex flex-col">
        <ThemeScript />
        <NextIntlClientProvider
          locale={locale}
          messages={messages}
          timeZone={timeZone}
        >
          <SkipLink />
          {children}
          <AiDisclosureBanner />
          <CookieConsentBanner />
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
