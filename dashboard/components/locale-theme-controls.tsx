import { LanguageSwitcher } from "@/components/language-switcher";
import { ThemeToggle } from "@/components/theme-toggle";
import { cn } from "@/lib/utils";

type LocaleThemeControlsProps = {
  className?: string;
};

export function LocaleThemeControls({ className }: LocaleThemeControlsProps) {
  return (
    <div className={cn("flex items-center gap-1.5", className)}>
      <LanguageSwitcher />
      <ThemeToggle />
    </div>
  );
}
