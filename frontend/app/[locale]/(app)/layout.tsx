import { AppShell } from "@/components/layout/app-shell";

// The shell renders its pages only once the client session is known, so Next's
// instant-navigation validation cannot prerender them. Opt out of that check
// (documented in next/dist/docs/app/guides/instant-navigation.md#opting-out).
export const instant = false;

export default function AppLayout({ children }: LayoutProps<"/[locale]">) {
  return <AppShell>{children}</AppShell>;
}
