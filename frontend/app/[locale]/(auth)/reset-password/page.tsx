import { Suspense } from "react";

import { ResetPasswordForm } from "@/features/auth/password-reset";

export default function Page() {
  return (
    <Suspense>
      <ResetPasswordForm />
    </Suspense>
  );
}
