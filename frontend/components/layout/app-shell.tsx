"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useEffect, type ReactNode } from "react";

import { ErrorState, FullPageSpinner } from "@/components/shared/states";
import { useMe } from "@/features/organizations/api";
import { ActiveOrganizationProvider } from "@/features/organizations/active-organization";
import { usePathname, useRouter } from "@/i18n/navigation";
import { authClient } from "@/lib/auth-client";
import { clearApiSession } from "@/lib/api/client";

import { Sidebar } from "./sidebar";

/**
 * Authenticated application frame. Session checks here are for navigation only;
 * the backend authorizes every request.
 */
export function AppShell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const queryClient = useQueryClient();
  const session = authClient.useSession();
  const me = useMe();

  const signedOut = !session.isPending && !session.data;
  const needsOnboarding = me.data && me.data.memberships.length === 0;

  useEffect(() => {
    if (signedOut) {
      clearApiSession();
      queryClient.clear();
      router.replace(`/sign-in?next=${encodeURIComponent(pathname)}`);
    } else if (needsOnboarding) {
      router.replace("/onboarding");
    }
  }, [signedOut, needsOnboarding, router, pathname, queryClient]);

  if (session.isPending || me.isLoading || signedOut || needsOnboarding) return <FullPageSpinner />;
  if (me.error || !me.data) {
    return (
      <div className="mx-auto max-w-lg p-10">
        <ErrorState error={me.error} onRetry={() => void me.refetch()} />
      </div>
    );
  }

  return (
    <ActiveOrganizationProvider me={me.data}>
      <div className="flex min-h-svh flex-col md:flex-row">
        <Sidebar />
        <main className="min-w-0 flex-1 px-6 py-8 md:px-10">
          <div className="mx-auto max-w-5xl">{children}</div>
        </main>
      </div>
    </ActiveOrganizationProvider>
  );
}
