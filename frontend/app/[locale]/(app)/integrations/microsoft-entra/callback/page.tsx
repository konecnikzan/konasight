import { Suspense } from "react";

import { EntraCallback } from "@/features/integrations/entra-callback";

// Client-gated page (see the (app) layout): opt out of instant-navigation validation.
export const instant = false;

export default function Page() {
  return (
    <Suspense>
      <EntraCallback />
    </Suspense>
  );
}
