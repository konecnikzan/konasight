import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const token = vi.fn();
vi.mock("@/lib/auth-client", () => ({ authClient: { token: () => token() } }));

import { ApiError, api, clearApiSession, setActiveOrganizationId } from "@/lib/api/client";

function jwt(expSeconds: number): string {
  const payload = btoa(JSON.stringify({ exp: expSeconds })).replace(/=+$/, "");
  return `h.${payload}.s`;
}

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

describe("api client", () => {
  const fetchMock = vi.fn();

  beforeEach(() => {
    clearApiSession();
    vi.stubGlobal("fetch", fetchMock);
    token.mockResolvedValue({ data: { token: jwt(Date.now() / 1000 + 900) }, error: null });
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    fetchMock.mockReset();
    token.mockReset();
  });

  it("sends the bearer token and the organization selector", async () => {
    setActiveOrganizationId("org-1");
    fetchMock.mockResolvedValue(jsonResponse(200, { ok: true }));
    await api("/members");
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/v1/members");
    expect(init.headers.Authorization).toMatch(/^Bearer /);
    expect(init.headers["X-Organization-Id"]).toBe("org-1");
  });

  it("omits the organization header for unscoped calls", async () => {
    setActiveOrganizationId("org-1");
    fetchMock.mockResolvedValue(jsonResponse(200, {}));
    await api("/me", { scoped: false });
    expect(fetchMock.mock.calls[0][1].headers["X-Organization-Id"]).toBeUndefined();
  });

  it("reuses a valid token across requests", async () => {
    fetchMock.mockResolvedValue(jsonResponse(200, {}));
    await api("/me", { scoped: false });
    await api("/me", { scoped: false });
    expect(token).toHaveBeenCalledTimes(1);
  });

  it("refreshes the token once on 401 and retries", async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(401, { error: { code: "token_expired" } }));
    fetchMock.mockResolvedValueOnce(jsonResponse(200, { ok: true }));
    await expect(api("/me", { scoped: false })).resolves.toEqual({ ok: true });
    expect(token).toHaveBeenCalledTimes(2);
  });

  it("raises ApiError with the backend error code", async () => {
    fetchMock.mockResolvedValue(jsonResponse(409, { error: { code: "last_owner", message: "x" } }));
    const error = await api("/members/1", { method: "DELETE" }).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).code).toBe("last_owner");
    expect((error as ApiError).status).toBe(409);
  });

  it("keeps error details, e.g. the existing tool behind a duplicate", async () => {
    const matches = [{ id: "t1", name: "ChatGPT", reason: "name", archived: false }];
    fetchMock.mockResolvedValue(
      jsonResponse(409, { error: { code: "duplicate_tool", message: "x", details: { matches } } }),
    );
    const error = (await api("/ai-tools", { method: "POST", body: {} }).catch((e: unknown) => e)) as ApiError;
    expect(error.code).toBe("duplicate_tool");
    expect(error.details).toEqual({ matches });
  });

  it("reports network failures with a dedicated code", async () => {
    fetchMock.mockRejectedValue(new TypeError("Failed to fetch"));
    await expect(api("/me")).rejects.toMatchObject({ code: "network" });
  });

  it("returns undefined for 204 responses", async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    await expect(api("/members/1", { method: "DELETE" })).resolves.toBeUndefined();
  });
});
