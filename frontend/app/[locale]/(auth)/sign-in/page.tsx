import { connection } from "next/server";
import { Suspense } from "react";

import { SignInForm, type SocialProvider } from "@/features/auth/sign-in-form";
import { serverEnv } from "@/lib/server/env";

async function SignIn() {
  // Read configuration at request time, not at build time.
  await connection();
  const env = serverEnv();
  const providers: SocialProvider[] = [];
  if (env.MICROSOFT_CLIENT_ID && env.MICROSOFT_CLIENT_SECRET) providers.push("microsoft");
  if (env.GOOGLE_CLIENT_ID && env.GOOGLE_CLIENT_SECRET) providers.push("google");
  return <SignInForm providers={providers} />;
}

export default function SignInPage() {
  return (
    <Suspense>
      <SignIn />
    </Suspense>
  );
}
