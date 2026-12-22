"use client"

import { lazy, Suspense, useState } from "react"
import { Activity, BarChart3, ClipboardCheck, FileClock, ImagePlus, Menu, Settings2, Shield, X } from "lucide-react"
import useSWR, { mutate } from "swr"
import { DashboardOverview } from "@/components/dashboard-overview"
import { HistoryWorkspace } from "@/components/history-workspace"
import { InspectionWorkspace } from "@/components/inspection-workspace"
import { ReviewWorkspace } from "@/components/review-workspace"
import { UploadWorkspace } from "@/components/upload-workspace"
const AnalyticsWorkspace = lazy(() => import("@/components/analytics-workspace").then((module) => ({ default: module.AnalyticsWorkspace })))
import { SettingsWorkspace } from "@/components/settings-workspace"
import { ReviewQueueWorkspace } from "@/components/review-queue-workspace"
import { API, requestJson, type Inspection, type InspectionList, type InspectionStats, type InspectorAccount, type ModelStatus } from "@/lib/api"

type Page = "dashboard" | "upload" | "inspection" | "review" | "review-form" | "history" | "analytics" | "settings"
const fetcher = <T,>(url: string) => requestJson<T>(url)

export function DashboardShell({ user, onLogout }: { user: Pick<InspectorAccount, "id" | "email" | "display_name" | "role">; onLogout: () => Promise<void> }) {
  const [page, setPage] = useState<Page>("dashboard")
  const [selected, setSelected] = useState<Inspection | null>(null)
  const [menuOpen, setMenuOpen] = useState(false)
  const [toast, setToast] = useState("")
  const { data: health, error: healthError, isLoading: loadingHealth } = useSWR<{ status?: string }>(`${API}/health`, fetcher)
  const { data: stats, error: statsError, isLoading: loadingStats } = useSWR<InspectionStats>(`${API}/inspections/stats`, fetcher)
  const { data: list, error: listError, isLoading: loadingList } = useSWR<InspectionList>(`${API}/inspections?limit=100`, fetcher)
  const { data: model, error: modelError, isLoading: loadingModel } = useSWR<ModelStatus>(`${API}/model/status`, fetcher)

  function notify(message: string) {
    setToast(message)
    window.setTimeout(() => setToast(""), 4200)
  }

  async function openInspection(record: Inspection) {
    try {
      const latest = await requestJson<Inspection>(`/inspections/${encodeURIComponent(record.inspection_id)}`)
      setSelected(latest)
      setPage("inspection")
    } catch (cause) { notify(cause instanceof Error ? cause.message : "Could not load inspection details.") }
  }

  async function refreshRecords() {
    await Promise.all([mutate(`${API}/inspections?limit=100`), mutate(`${API}/inspections?limit=500`), mutate(`${API}/inspections/stats`), mutate(`${API}/health`), mutate(`${API}/model/status`)])
  }

  async function openReview(record: Inspection) {
    try {
      const latest = await requestJson<Inspection>(`/inspections/${encodeURIComponent(record.inspection_id)}`)
      setSelected(latest)
      setPage("review-form")
    } catch (cause) { notify(cause instanceof Error ? cause.message : "Could not load inspection details.") }
  }

  const navItems: { key: Page; label: string; icon: typeof Activity; count?: number }[] = [
    { key: "dashboard", label: "Overview", icon: Activity },
    { key: "upload", label: "New inspection", icon: ImagePlus },
    { key: "review", label: "Human review", icon: ClipboardCheck, count: stats?.pending },
    { key: "history", label: "History", icon: FileClock },
    { key: "analytics", label: "Analytics", icon: BarChart3 },
    { key: "settings", label: "Settings", icon: Settings2 },
  ]

  function navigate(next: Page) {
    if ((next === "inspection" || next === "review-form") && !selected) { notify("Open an inspection record first."); return }
    setPage(next)
    setMenuOpen(false)
  }

  return <div className="app-shell">
    {menuOpen && <button className="mobile-scrim" aria-label="Close navigation" onClick={() => setMenuOpen(false)} />}
    <aside className={`sidebar ${menuOpen ? "mobile-open" : ""}`} aria-label="Main navigation">
      <div className="brand"><span className="brand-mark"><Shield size={21} /></span><div><div className="brand-title">CoatGuard AI</div><div className="brand-subtitle">SURFACE INTELLIGENCE</div></div><button className="mobile-menu" aria-label="Close navigation" onClick={() => setMenuOpen(false)}><X size={18} /></button></div>
      <div className="nav-caption">Inspection workspace</div><nav className="nav-list">{navItems.map(({ key, label, icon: Icon, count }) => <button key={key} className={`nav-button ${page === key || (key === "review" && page === "review-form") ? "active" : ""}`} aria-current={page === key || (key === "review" && page === "review-form") ? "page" : undefined} onClick={() => navigate(key)}><Icon size={17} /><span className="nav-label">{label}</span>{count ? <span className="nav-count">{count}</span> : null}</button>)}</nav>
      <div className="sidebar-bottom"><div className="nav-caption">Session telemetry</div><div className="backend-card"><div className="backend-line"><span>API connection</span><span className="backend-value"><span className={`status-dot ${!loadingHealth && health?.status !== "healthy" ? "offline" : ""}`} />{loadingHealth ? "Checking" : health?.status === "healthy" ? "Online" : healthError ? "Unavailable" : "Unknown"}</span></div><div className="backend-line"><span>AI model</span><span className="backend-value">{loadingModel ? "Checking" : model?.available === true || model?.status === "available" ? "Available" : modelError ? "Unavailable" : "Not ready"}</span></div><div className="backend-line"><span>Active record</span><span className="backend-value">{selected?.component_id || "—"}</span></div><div className="backend-line"><span>Pending review</span><span className="backend-value">{stats?.pending ?? "—"}</span></div><div className="backend-line"><span>Total records</span><span className="backend-value">{stats?.total ?? "—"}</span></div></div></div>
    </aside>
    <div className="workspace"><header className="topbar"><div className="topbar-left"><button className="mobile-menu" aria-label="Open navigation" onClick={() => setMenuOpen(true)}><Menu size={19} /></button><span className="breadcrumb">Quality assurance</span><span aria-hidden="true" className="breadcrumb">/</span><span className="topbar-title">{page === "dashboard" ? "Overview" : page === "upload" ? "New inspection" : page === "history" ? "Inspection history" : page === "review" ? "Human review queue" : page === "review-form" ? "Human review" : page === "analytics" ? "Analytics" : page === "settings" ? "Settings" : "Inspection result"}</span></div><div className="topbar-right"><span className="topbar-status"><span className={`status-dot ${!loadingHealth && health?.status !== "healthy" ? "offline" : ""}`} />{loadingHealth ? "API checking" : health?.status === "healthy" ? "API connected" : "API unavailable"}</span><span className="topbar-user">{user.display_name} <span className="role-pill">{user.role}</span></span><button className="button button-quiet signout-button" onClick={() => void onLogout()}>Sign out</button></div></header>
      <main className="page-content">{(statsError || listError) && page === "dashboard" && <div className="error-banner" role="status">The API could not be reached. Confirm the FastAPI service is running and COATGUARD_API_URL points to it.</div>}{page === "dashboard" && <DashboardOverview stats={stats} inspections={list?.inspections ?? []} model={model} health={health} loading={loadingStats || loadingList} onOpenInspection={openInspection} onNavigate={(next) => navigate(next)} />}{page === "upload" && <UploadWorkspace onBack={() => navigate("dashboard")} onCreated={async (record) => { setSelected(record); await refreshRecords(); setPage("inspection"); notify("Inspection record created.") }} />}{page === "history" && <HistoryWorkspace onOpen={openInspection} notify={notify} onDeleted={(id) => { if (selected?.inspection_id === id) setSelected(null); void refreshRecords() }} />}{page === "inspection" && selected && <InspectionWorkspace record={selected} onBack={() => navigate("history")} onOpenReview={() => navigate("review-form")} notify={notify} />}{page === "review" && <ReviewQueueWorkspace onReview={openReview} />}{page === "review-form" && selected && <ReviewWorkspace record={selected} onBack={() => navigate("inspection")} notify={notify} onSaved={(record) => { setSelected(record); setPage("inspection") }} />}{page === "analytics" && <Suspense fallback={<div className="panel empty-state" role="status">Loading analytics…</div>}><AnalyticsWorkspace stats={stats} model={model} health={health} /></Suspense>}{page === "settings" && <SettingsWorkspace user={user} health={health} model={model} stats={stats} loadingHealth={loadingHealth} loadingModel={loadingModel} onRefresh={refreshRecords} />}</main>
    </div>{toast && <div className="toast" role="status">{toast}</div>}
  </div>
}
