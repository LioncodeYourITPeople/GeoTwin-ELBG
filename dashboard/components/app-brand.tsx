import { cn } from "@/lib/utils";

type AppBrandProps = {
  className?: string;
  size?: "sm" | "md" | "lg";
};

const sizeClasses = {
  sm: "text-lg",
  md: "text-xl sm:text-2xl",
  lg: "text-2xl sm:text-3xl",
};

export function AppBrand({ className, size = "md" }: AppBrandProps) {
  return (
    <span
      className={cn(
        "font-brand font-bold leading-none tracking-tight",
        sizeClasses[size],
        className,
      )}
    >
      Geo<span className="text-primary">Twin</span>
    </span>
  );
}
