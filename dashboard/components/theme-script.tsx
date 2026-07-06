import { THEME_COOKIE } from "@/lib/theme-config";

/** Applies the theme cookie before paint to avoid a light-mode flash. */
export function ThemeScript() {
  const source = `
(function () {
  try {
    var match = document.cookie.match(/(?:^|; )${THEME_COOKIE}=([^;]+)/);
    var theme = match ? decodeURIComponent(match[1]) : "light";
    document.documentElement.classList.toggle("dark", theme === "dark");
  } catch (_) {}
})();
`;

  return (
    <script
      dangerouslySetInnerHTML={{ __html: source }}
    />
  );
}
