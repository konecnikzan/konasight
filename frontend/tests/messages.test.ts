import { describe, expect, it } from "vitest";

import en from "@/messages/en.json";
import sl from "@/messages/sl.json";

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
  const slFlat = flatten(sl);

  it("have identical keys in English and Slovenian", () => {
    expect(Object.keys(slFlat).sort()).toEqual(Object.keys(enFlat).sort());
  });

  it("use the same placeholders in every message", () => {
    for (const key of Object.keys(enFlat)) {
      expect(placeholders(slFlat[key]), key).toEqual(placeholders(enFlat[key]));
    }
  });

  it("have no empty messages", () => {
    for (const [key, value] of Object.entries({ ...enFlat, ...slFlat })) {
      expect(value.trim(), key).not.toBe("");
    }
  });

  it("translate every backend error code the API returns", () => {
    const backendCodes = [
      "unauthorized", "token_expired", "invalid_token", "forbidden", "not_found", "validation_error",
      "organization_required", "organization_not_found", "owner_required", "last_owner", "already_member",
      "invitation_pending", "invitation_not_found", "invitation_unavailable", "invitation_expired",
      "invitation_email_mismatch", "email_not_verified", "department_not_found", "department_name_taken",
      "member_not_found", "user_email_conflict", "auth_unavailable", "service_unavailable", "internal_error",
    ];
    for (const code of backendCodes) expect(enFlat[`errors.${code}`], code).toBeDefined();
  });
});
