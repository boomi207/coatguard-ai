import assert from "node:assert/strict"
import { execFileSync } from "node:child_process"
import { mkdtempSync, readFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { pathToFileURL } from "node:url"

const dir = mkdtempSync(join(tmpdir(), "coatguard-reset-"))
execFileSync(
  process.execPath,
  [
    join(process.cwd(), "node_modules/typescript/bin/tsc"),
    join(process.cwd(), "lib/api.ts"),
    join(process.cwd(), "lib/password-reset.ts"),
    "--ignoreConfig",
    "--outDir", dir,
    "--target", "es2020",
    "--module", "es2020",
    "--skipLibCheck",
  ],
  { stdio: "inherit" },
)
const api = await import(pathToFileURL(join(dir, "api.js")).href)
const reset = await import(pathToFileURL(join(dir, "password-reset.js")).href)

assert.equal(reset.PASSWORD_RESET_MIN_LENGTH, 12)
assert.equal(reset.passwordResetError("short", "short"), "Password must be at least 12 characters.")
assert.equal(reset.passwordResetError("a".repeat(12), "b".repeat(12)), "Passwords do not match.")
assert.equal(reset.passwordResetError("a".repeat(12), "a".repeat(12)), null)
const payload = reset.buildPasswordResetPayload("user@example.com", "a".repeat(12))
assert.deepEqual(payload, { email: "user@example.com", new_password: "a".repeat(12) })
assert.equal("confirm_password" in payload, false)
assert.equal("confirmPassword" in payload, false)

const calls = []
function mockResponse(payload, status = 200) {
  globalThis.fetch = async (url, init) => {
    calls.push({ url: String(url), init })
    return new Response(JSON.stringify(payload), {
      status,
      headers: { "content-type": "application/json" },
    })
  }
}

mockResponse({ message: "Password reset successfully." })
await api.requestJson("/auth/reset-password", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
})
assert.equal(calls.at(-1).url, "/api/backend/auth/reset-password")
assert.equal(calls.at(-1).init.method, "POST")
const sent = JSON.parse(calls.at(-1).init.body)
assert.equal(sent.email, "user@example.com")
assert.equal(sent.new_password, "a".repeat(12))
assert.equal("confirm_password" in sent, false)

let unauthorizedCalls = 0
api.setUnauthorizedHandler(() => { unauthorizedCalls += 1 })
mockResponse({ detail: "Authentication required." }, 401)
await assert.rejects(
  api.requestJson("/auth/reset-password", { method: "POST", body: "{}" }),
  /Authentication required\./,
)
assert.equal(unauthorizedCalls, 1, "401 reset request should invoke the global unauthorized handler")

mockResponse({ detail: "Administrator access required." }, 403)
await assert.rejects(
  api.requestJson("/auth/reset-password", { method: "POST", body: "{}" }),
  /Administrator access required\./,
)
assert.equal(unauthorizedCalls, 1, "403 reset request should not invoke the unauthorized handler")

mockResponse({ detail: [{ msg: "String should have at least 12 characters" }] }, 422)
await assert.rejects(
  api.requestJson("/auth/reset-password", { method: "POST", body: "{}" }),
  /at least 12 characters/,
)

const settingsSource = readFileSync(join(process.cwd(), "components/settings-workspace.tsx"), "utf8")
assert.match(settingsSource, /user\.role === "admin" \? `\$\{API\}\/auth\/inspectors` : null/)
assert.match(settingsSource, /user\.role === "admin" \? <div className="account-admin">/)
assert.match(settingsSource, /passwordResetError\(newPassword, confirmPassword\)/)
assert.match(settingsSource, /buildPasswordResetPayload\(email, newPassword\)/)
assert.match(settingsSource, /\/auth\/reset-password/)
assert.match(settingsSource, /if \(resetting\) return/)
assert.match(settingsSource, /disabled=\{resetting \|\| resetTargets\.length === 0\}/)
assert.match(settingsSource, /formElement\.reset\(\)/)
assert.match(settingsSource, /type=\{showResetPasswords \? "text" : "password"\}/)
assert.match(settingsSource, /autoComplete="new-password"/)
assert.equal(/console\.log/.test(settingsSource), false, "password reset UI must not log values")

console.log("frontend password reset checks passed")
