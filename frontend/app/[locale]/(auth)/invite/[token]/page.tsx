import { Suspense } from "react";

import { AcceptInvitation } from "@/features/members/accept-invitation";

export default function InvitePage() {
  return (
    <Suspense>
      <AcceptInvitation />
    </Suspense>
  );
}
