import { Suspense } from "react";

import { ForgotPasswordForm } from "@/features/auth/password-reset";

export default function Page() {
  return (
    <Suspense>
      <ForgotPasswordForm />
    </Suspense>
  );
}
