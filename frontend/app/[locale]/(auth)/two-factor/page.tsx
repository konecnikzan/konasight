import { Suspense } from "react";

import { TwoFactorChallenge } from "@/features/auth/two-factor-challenge";

export default function Page() {
  return (
    <Suspense>
      <TwoFactorChallenge />
    </Suspense>
  );
}
