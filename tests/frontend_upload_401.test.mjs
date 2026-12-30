import assert from "node:assert/strict"
import { execFileSync } from "node:child_process"
import { mkdtempSync } from "node:fs"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { pathToFileURL } from "node:url"

const dir = mkdtempSync(join(tmpdir(), "coatguard-api-"))
execFileSync(
  process.execPath,
  [
    join(process.cwd(), "node_modules/typescript/bin/tsc"),
    join(process.cwd(), "lib/api.ts"),
    "--ignoreConfig",
    "--outDir", dir,
    "--target", "es2020",
    "--module", "es2020",
    "--skipLibCheck",
  ],
  { stdio: "inherit" },
)
const api = await import(pathToFileURL(join(dir, "api.js")).href)

class MockXHR {
  constructor() {
    this.upload = { listeners: {}, addEventListener(type, fn) { this.listeners[type] = fn } }
    this.listeners = {}
    this.headers = {}
  }
  open(method, url) { this.method = method; this.url = url }
  addEventListener(type, fn) { this.listeners[type] = fn }
  getResponseHeader(name) { return this.headers[name.toLowerCase()] ?? null }
  send() {
    queueMicrotask(() => {
      const response = MockXHR.next
      this.status = response.status
      this.responseText = response.body
      this.headers = { "content-type": response.contentType ?? "application/json" }
      this.listeners.load?.()
    })
  }
}
MockXHR.next = { status: 200, body: "{}", contentType: "application/json" }
globalThis.XMLHttpRequest = MockXHR

const image = typeof File === "function"
  ? new File(["x"], "part.png", { type: "image/png" })
  : new Blob(["x"], { type: "image/png" })

let unauthorizedCalls = 0
api.setUnauthorizedHandler(() => { unauthorizedCalls += 1 })

MockXHR.next = { status: 401, body: JSON.stringify({ detail: "Authentication required." }), contentType: "application/json" }
await assert.rejects(api.uploadFile(image), /Authentication required\./)
assert.equal(unauthorizedCalls, 1, "401 upload should invoke the unauthorized handler once")

MockXHR.next = {
  status: 200,
  body: JSON.stringify({ filename: "abc123.png", original_filename: "part.png", width: 10, height: 10, size_bytes: 1, format: "PNG" }),
  contentType: "application/json",
}
const uploaded = await api.uploadFile(image)
assert.equal(uploaded.filename, "abc123.png")
assert.equal(unauthorizedCalls, 1, "successful upload should not invoke the unauthorized handler")

MockXHR.next = { status: 400, body: JSON.stringify({ detail: "Only JPG, JPEG and PNG images are allowed." }), contentType: "application/json" }
await assert.rejects(api.uploadFile(image), /Only JPG, JPEG and PNG images are allowed\./)
assert.equal(unauthorizedCalls, 1, "non-401 upload error should not invoke the unauthorized handler")

MockXHR.next = { status: 401, body: JSON.stringify({ detail: "Authentication required." }), contentType: "application/json" }
const concurrent = await Promise.allSettled([api.uploadFile(image), api.uploadFile(image)])
assert.equal(concurrent.every((result) => result.status === "rejected"), true)
assert.equal(unauthorizedCalls, 3, "concurrent 401 uploads should each invoke the idempotent handler")

console.log("frontend upload 401 checks passed")
