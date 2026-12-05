/**
 * Entry point for the Better Auth CLI (`pnpm auth:migrate`), which expects an
 * exported `auth` instance. The application itself uses the lazy `getAuth()`.
 */
import { getAuth } from "./auth";

export const auth = getAuth();
