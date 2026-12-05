"use client";

import { authClient } from "@/lib/auth-client";

/** Error thrown for any non-2xx API response, carrying the backend error code and details. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly details: Record<string, unknown> = {},
  ) {
    super(message);
    this.name = "ApiError";
  }
}

// --- Access token (Better Auth JWT, kept in memory only) ---------------------

let cachedToken: { value: string; expiresAt: number } | null = null;
let inflight: Promise<string> | null = null;

function decodeExpiry(token: string): number {
  try {
    const payload = JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
    return typeof payload.exp === "number" ? payload.exp * 1000 : 0;
  } catch {
    return 0;
  }
}

async function fetchToken(): Promise<string> {
  const { data, error } = await authClient.token();
  if (error || !data?.token) throw new ApiError(401, "unauthorized", "No session");
  cachedToken = { value: data.token, expiresAt: decodeExpiry(data.token) };
  return data.token;
}

async function getToken(forceRefresh = false): Promise<string> {
  // Refresh a minute before expiry to avoid sending tokens that expire in flight.
  if (!forceRefresh && cachedToken && cachedToken.expiresAt - Date.now() > 60_000) {
    return cachedToken.value;
  }
  inflight ??= fetchToken().finally(() => {
    inflight = null;
  });
  return inflight;
}

export function clearApiSession(): void {
  cachedToken = null;
  activeOrganizationId = null;
}

// --- Active organization (a selector only; the backend checks membership) ----

let activeOrganizationId: string | null = null;

export function setActiveOrganizationId(id: string | null): void {
  activeOrganizationId = id;
}

// --- Request -------------------------------------------------------------------

interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "DELETE";
  body?: unknown;
  /** Send X-Organization-Id. Defaults to true. */
  scoped?: boolean;
}

export async function api<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = "GET", body, scoped = true } = options;

  const send = async (token: string) => {
    const headers: Record<string, string> = { Authorization: `Bearer ${token}` };
    if (body !== undefined) headers["Content-Type"] = "application/json";
    if (scoped && activeOrganizationId) headers["X-Organization-Id"] = activeOrganizationId;
    return fetch(`/api/v1${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      cache: "no-store",
    });
  };

  let response: Response;
  try {
    response = await send(await getToken());
    if (response.status === 401) response = await send(await getToken(true));
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError(0, "network", "Network error");
  }

  if (response.status === 204) return undefined as T;
  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    const err = payload?.error;
    throw new ApiError(
      response.status,
      err?.code ?? "generic",
      err?.message ?? response.statusText,
      err?.details ?? {},
    );
  }
  return payload as T;
}
