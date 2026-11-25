import { describe, expect, it } from "vitest";
import { duplicateEmailMessage, validateSignup } from "./registration";

describe("registration responses", () => {
  it("rejects a concealed duplicate instead of showing success", () => {
    expect(() => validateSignup({ error: null, data: { user: { identities: [] }, session: null } })).toThrow(duplicateEmailMessage);
  });
  it.each(["user_already_exists", "email_exists"])("translates %s", code => {
    expect(() => validateSignup({ error: { code, message: "Auth failure" }, data: { user: null, session: null } })).toThrow(duplicateEmailMessage);
  });
  it("allows a new account awaiting confirmation", () => {
    expect(() => validateSignup({ error: null, data: { user: { identities: [{}] }, session: null } })).not.toThrow();
  });
  it("preserves provider failures and rejects missing user data", () => {
    expect(() => validateSignup({ error: { message: "Rate limit" }, data: { user: null, session: null } })).toThrow("Rate limit");
    expect(() => validateSignup({ error: null, data: { user: null, session: null } })).toThrow("Chưa xác nhận");
  });
});
