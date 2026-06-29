/** Subtle icon badge — single restrained style for cards and stat groups. */
export const ICON_BADGE = "bg-primary/10 text-primary";

export function highlightIconClass(index = 0): string {
  void index;
  return ICON_BADGE;
}

export const SELECTED_LIST_ITEM =
  "border-primary/25 border-l-2 border-l-primary/40 bg-accent/25";

export const LINK_HIGHLIGHT =
  "font-medium text-primary underline-offset-4 hover:underline";

export const HIGHLIGHT_CALLOUT = "border-border/70 bg-muted/25";
