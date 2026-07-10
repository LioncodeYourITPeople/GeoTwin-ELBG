import Link from "next/link";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { rewriteManualHref } from "@/lib/user-manuals-shared";
import { cn } from "@/lib/utils";
import { LINK_HIGHLIGHT } from "@/lib/theme-highlights";

type MarkdownContentProps = {
  content: string;
  className?: string;
};

export function MarkdownContent({ content, className }: MarkdownContentProps) {
  return (
    <div className={cn("manual-content", className)}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          a: ({ href = "", children, ...props }) => {
            const resolved = rewriteManualHref(href);
            const external =
              resolved.startsWith("http://") ||
              resolved.startsWith("https://") ||
              resolved.startsWith("mailto:");

            if (external) {
              return (
                <a
                  href={resolved}
                  target="_blank"
                  rel="noreferrer"
                  className={LINK_HIGHLIGHT}
                  {...props}
                >
                  {children}
                </a>
              );
            }

            return (
              <Link href={resolved} className={LINK_HIGHLIGHT} {...props}>
                {children}
              </Link>
            );
          },
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}
