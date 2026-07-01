import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

type PageHeaderProps = {
  icon: LucideIcon;
  title: string;
  description?: ReactNode;
  meta?: ReactNode;
  actions?: ReactNode;
};

export function PageHeader({
  icon: Icon,
  title,
  description,
  meta,
  actions,
}: PageHeaderProps) {
  return (
    <section className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
      <div className="space-y-2">
        <div className="flex items-center gap-2">
          <Icon className="size-5 shrink-0 text-primary" />
          <h1 className="page-title-accent text-3xl font-semibold tracking-tight">
            {title}
          </h1>
        </div>
        {description ? (
          <div className="max-w-2xl text-muted-foreground">{description}</div>
        ) : null}
        {meta ? <p className="text-sm text-muted-foreground">{meta}</p> : null}
      </div>
      {actions ? (
        <div className="flex shrink-0 flex-wrap gap-2">{actions}</div>
      ) : null}
    </section>
  );
}
