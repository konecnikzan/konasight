import { betterAuth } from "better-auth";
import { nextCookies } from "better-auth/next-js";
import { jwt, twoFactor } from "better-auth/plugins";
import { Pool } from "pg";

import { serverEnv } from "./server/env";
import { sendAuthEmail } from "./server/mailer";

/**
 * Better Auth owns identity only: users, credentials, sessions and 2FA, stored
 * in the Postgres `auth` schema under its own database role. Organizations,
 * memberships and authorization live in the FastAPI backend, which verifies the
 * short-lived JWTs issued here against /api/auth/jwks.
 * See docs/adr/0002-auth-better-auth.md.
 */
function createAuth() {
  const env = serverEnv();

  const socialProviders = {
    ...(env.MICROSOFT_CLIENT_ID && env.MICROSOFT_CLIENT_SECRET
      ? {
          microsoft: {
            clientId: env.MICROSOFT_CLIENT_ID,
            clientSecret: env.MICROSOFT_CLIENT_SECRET,
            tenantId: env.MICROSOFT_TENANT_ID,
          },
        }
      : {}),
    ...(env.GOOGLE_CLIENT_ID && env.GOOGLE_CLIENT_SECRET
      ? { google: { clientId: env.GOOGLE_CLIENT_ID, clientSecret: env.GOOGLE_CLIENT_SECRET } }
      : {}),
  };

  return betterAuth({
    appName: "KonaSight",
    baseURL: env.BETTER_AUTH_URL,
    secret: env.BETTER_AUTH_SECRET,
    database: new Pool({
      connectionString: env.AUTH_DATABASE_URL,
      options: "-c search_path=auth",
      max: 10,
    }),
    emailAndPassword: {
      enabled: true,
      requireEmailVerification: true,
      minPasswordLength: 12,
      revokeSessionsOnPasswordReset: true,
      sendResetPassword: async ({ user, url }) => {
        void sendAuthEmail("resetPassword", user.email, url);
      },
    },
    emailVerification: {
      sendOnSignUp: true,
      autoSignInAfterVerification: true,
      sendVerificationEmail: async ({ user, url }) => {
        // Not awaited, to avoid leaking account existence through timing.
        void sendAuthEmail("verifyEmail", user.email, url);
      },
    },
    socialProviders,
    session: {
      expiresIn: 60 * 60 * 24 * 7,
      updateAge: 60 * 60 * 24,
    },
    rateLimit: { enabled: true },
    advanced: {
      database: { generateId: "uuid" },
      useSecureCookies: env.NODE_ENV === "production",
    },
    plugins: [
      jwt({
        jwt: {
          issuer: env.BETTER_AUTH_URL,
          audience: env.BETTER_AUTH_URL,
          expirationTime: "15m",
          // Minimal claims: the backend needs identity, nothing else.
          definePayload: ({ user }) => ({
            email: user.email,
            emailVerified: user.emailVerified,
            name: user.name,
          }),
        },
      }),
      twoFactor({ issuer: "KonaSight" }),
      nextCookies(),
    ],
  });
}

type Auth = ReturnType<typeof createAuth>;
const globalForAuth = globalThis as unknown as { konasightAuth?: Auth };

/** Lazily created so `next build` does not require runtime secrets. */
export function getAuth(): Auth {
  globalForAuth.konasightAuth ??= createAuth();
  return globalForAuth.konasightAuth;
}
