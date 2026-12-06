import { describe, expect, it } from "vitest";

import { routing } from "@/i18n/routing";
import en from "@/messages/en.json";

/** Every catalog in messages/, keyed by locale. */
const catalogs = Object.fromEntries(
  Object.entries(import.meta.glob<Tree>("../messages/*.json", { eager: true, import: "default" })).map(
    ([path, tree]) => [path.split("/").pop()!.replace(".json", ""), tree],
  ),
);

type Tree = { [key: string]: string | Tree };

function flatten(tree: Tree, prefix = ""): Record<string, string> {
  return Object.entries(tree).reduce<Record<string, string>>((acc, [key, value]) => {
    const path = prefix ? `${prefix}.${key}` : key;
    return typeof value === "string" ? { ...acc, [path]: value } : { ...acc, ...flatten(value, path) };
  }, {});
}

/** Top-level ICU argument names, e.g. `{count, plural, ...}` -> "count". */
function placeholders(message: string): string[] {
  const names = new Set<string>();
  let depth = 0;
  for (let i = 0; i < message.length; i++) {
    if (message[i] === "{") {
      if (depth === 0) names.add(message.slice(i + 1).split(/[,}]/)[0].trim());
      depth++;
    } else if (message[i] === "}") depth--;
  }
  return [...names].sort();
}

describe("translation catalogs", () => {
  const enFlat = flatten(en);
  const others = Object.entries(catalogs).filter(([locale]) => locale !== "en");

  it("exist for exactly the supported locales", () => {
    expect(Object.keys(catalogs).sort()).toEqual([...routing.locales].sort());
  });

  it("name every supported locale", () => {
    for (const locale of routing.locales) expect(enFlat[`locales.${locale}`], locale).toBeDefined();
  });

  it.each(others)("%s has the same keys and placeholders as English", (_locale, tree) => {
    const flat = flatten(tree);
    expect(Object.keys(flat).sort()).toEqual(Object.keys(enFlat).sort());
    for (const key of Object.keys(enFlat)) expect(placeholders(flat[key]), key).toEqual(placeholders(enFlat[key]));
  });

  it("have no empty messages", () => {
    for (const tree of Object.values(catalogs)) {
      for (const [key, value] of Object.entries(flatten(tree))) expect(value.trim(), key).not.toBe("");
    }
  });

  it("translate every backend error code the API returns", () => {
    const backendCodes = [
      "unauthorized", "token_expired", "invalid_token", "forbidden", "not_found", "validation_error",
      "organization_required", "organization_not_found", "owner_required", "last_owner", "already_member",
      "invitation_pending", "invitation_not_found", "invitation_unavailable", "invitation_expired",
      "invitation_email_mismatch", "email_not_verified", "department_not_found", "department_name_taken",
      "member_not_found", "user_email_conflict", "auth_unavailable", "service_unavailable", "internal_error",
      "ai_tool_not_found", "ai_tool_archived", "catalog_entry_not_found", "invalid_website", "invalid_tool_name",
      "invalid_domain", "invalid_alias", "owner_not_member", "duplicate_tool", "possible_duplicate", "alias_taken",
      "alias_protected", "alias_not_found", "integration_not_configured", "integration_already_connected",
      "integration_not_connected", "invalid_connect_state", "connect_expired", "connect_declined", "consent_mismatch",
      "consent_not_effective", "tenant_already_connected", "sync_in_progress", "queue_unavailable", "sign_in_failed",
      "personal_account", "guest_account", "integration_misconfigured", "provider_unavailable",
      "discovered_app_not_found", "discovered_app_already_linked", "discovered_app_not_ignored",
    ];
    for (const code of backendCodes) expect(enFlat[`errors.${code}`], code).toBeDefined();
  });
});
