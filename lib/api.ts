export type InspectorAccount = { id: number; email: string; display_name: string; role: "admin" | "inspector"; active: number }

export type Inspection = {
  inspection_id: string
  component_id: string
  component_name: string
  image_filename: string
  original_filename: string
  upload_date: string
  inspection_status: string
  ai_prediction: string | null
  ai_confidence: number | null
  ai_model_version: string | null
  inspector_decision: string | null
  human_correction: string | null
  inspector_name: string | null
  inspector_notes: string | null
  reviewed_at: string | null
}

export type InspectionStats = {
  total: number
  pending: number
  reviewed: number
  accepted: number
  rejected: number
  corrected: number
  [key: string]: number
}

export type InspectionList = { count: number; inspections: Inspection[] }
export type ModelStatus = { available?: boolean; status?: string; version?: string | null; reason?: string; model_version?: string | null; message?: string }
export type UploadResult = { filename: string; original_filename: string; width: number; height: number; size_bytes: number; format: string }
export type AnalysisResult = {
  inspection: Inspection
  model: ModelStatus
  prediction: { prediction: string; confidence: number; model_version: string; reliable?: boolean; reliability_note?: string } | null
  candidate_regions: { region_count?: number; count?: number; regions?: Array<Record<string, unknown>>; [key: string]: unknown }
}

export const API = "/api/backend"

type UnauthorizedHandler = () => void
let unauthorizedHandler: UnauthorizedHandler | null = null

export function setUnauthorizedHandler(handler: UnauthorizedHandler | null) {
  unauthorizedHandler = handler
}

const PUBLIC_AUTH_PATHS = ["/auth/login", "/auth/signup", "/auth/status", "/auth/me", "/auth/logout"]

function isPublicAuthPath(path: string) {
  const normalized = path.startsWith(API) ? path.slice(API.length) : path
  return PUBLIC_AUTH_PATHS.some((publicPath) => normalized === publicPath || normalized.startsWith(`${publicPath}?`))
}

function handleUnauthorizedResponse(status: number, path: string) {
  if (status === 401 && !isPublicAuthPath(path)) {
    try { unauthorizedHandler?.() } catch {}
  }
}

function responseError(payload: unknown, status: number) {
  const detail = payload && typeof payload === "object" && "detail" in payload ? (payload as { detail: unknown }).detail : payload
  return Array.isArray(detail) ? detail.map((item) => typeof item === "object" && item && "msg" in item ? String(item.msg) : String(item)).join("; ") : String(detail || `Request failed (${status})`)
}

export async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const url = path.startsWith(API) ? path : `${API}${path}`
  const response = await fetch(url, { credentials: "same-origin", ...init })
  const contentType = response.headers.get("content-type") ?? ""
  const payload = contentType.includes("application/json") ? await response.json() : await response.text()
  if (!response.ok) {
    handleUnauthorizedResponse(response.status, path)
    throw new Error(responseError(payload, response.status))
  }
  return payload as T
}

export function uploadFile(file: File, onProgress?: (percent: number) => void): Promise<UploadResult> {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest()
    request.open("POST", `${API}/upload`)
    request.responseType = "text"
    request.upload.addEventListener("progress", (event) => {
      if (event.lengthComputable) onProgress?.(Math.round((event.loaded / event.total) * 100))
    })
    request.addEventListener("error", () => reject(new Error("Image upload failed. Check the API connection and try again.")))
    request.addEventListener("load", () => {
      const contentType = request.getResponseHeader("content-type") ?? ""
      let payload: unknown = request.responseText
      if (contentType.includes("application/json")) {
        try { payload = JSON.parse(request.responseText) } catch { payload = request.responseText }
      }
      if (request.status >= 200 && request.status < 300) resolve(payload as UploadResult)
      else {
        handleUnauthorizedResponse(request.status, "/upload")
        reject(new Error(responseError(payload, request.status)))
      }
    })
    const form = new FormData()
    form.append("file", file)
    request.send(form)
  })
}

export function imageUrl(filename: string) {
  return `${API}/uploads/${encodeURIComponent(filename)}`
}

export function overlayUrl(inspectionId: string) {
  return `${API}/inspections/${encodeURIComponent(inspectionId)}/overlay`
}

export function statusClass(value?: string | null) {
  const normalized = (value ?? "").toLowerCase()
  if (normalized.includes("accept") || normalized.includes("clean") || normalized === "reviewed") return "pill pill-green"
  if (normalized.includes("reject") || normalized.includes("defect")) return "pill pill-red"
  if (normalized.includes("pending") || normalized.includes("correct")) return "pill pill-amber"
  return "pill"
}

export function formatDate(value?: string | null) {
  if (!value) return "—"
  const date = new Date(value.replace(" ", "T"))
  return Number.isNaN(date.getTime()) ? value : new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" }).format(date)
}
