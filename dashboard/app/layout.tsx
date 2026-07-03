import type { Metadata } from "next";
import { Fira_Code, Outfit, Syne } from "next/font/google";
import { cookies } from "next/headers";
import { NextIntlClientProvider } from "next-intl";
import { routing } from "@/i18n/routing";
import "./globals.css";

const outfit = Outfit({
  subsets: ["latin"],
  variable: "--font-sans",
});

const firaCode = Fira_Code({
  subsets: ["latin"],
  variable: "--font-mono",
});

const syne = Syne({
  subsets: ["latin"],
  weight: ["700", "800"],
  variable: "--font-brand",
});

export const metadata: Metadata = {
  title: "GeoTwin Dashboard",
  description: "Local Digital Twin for smart and sustainable communities",
};

async function getLocale(): Promise<string> {
  const cookieStore = await cookies();
  const locale = cookieStore.get("NEXT_LOCALE")?.value;
  if (locale && routing.locales.includes(locale as (typeof routing.locales)[number])) {
    return locale;
  }
  return routing.defaultLocale;
}

async function loadMessages(locale: string) {
  try {
    const messages = await import(`../messages/${locale}.json`);
    return messages.default;
  } catch {
    const fallback = await import(`../messages/${routing.defaultLocale}.json`);
    return fallback.default;
  }
}

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const locale = await getLocale();
  const messages = await loadMessages(locale);

  return (
    <html
      lang={locale}
      className={`${outfit.variable} ${firaCode.variable} ${syne.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col">
        <NextIntlClientProvider
          locale={locale}
          messages={messages}
          timeZone="Europe/Athens"
          now={new Date()}
          formats={{}}
        >
          {children}
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
