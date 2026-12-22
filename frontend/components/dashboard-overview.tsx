import { Activity, ArrowRight, CheckCircle2, ClipboardCheck, Factory, ImagePlus, ShieldAlert, Sparkles } from "lucide-react"
import type { Inspection, InspectionStats, ModelStatus } from "@/lib/api"
import { formatDate, statusClass } from "@/lib/api"

const cards = [
  { key: "total", label: "Total inspections", note: "All recorded components", icon: ClipboardCheck },
  { key: "pending", label: "Awaiting review", note: "Inspector action required", icon: Activity },
  { key: "accepted", label: "Accepted", note: "Approved by inspectors", icon: CheckCircle2 },
  { key: "rejected", label: "Rejected", note: "Flagged for follow-up", icon: ShieldAlert },
] as const

export function DashboardOverview({ stats, inspections, model, health, loading, onOpenInspection, onNavigate }: {
  stats?: InspectionStats
  inspections: Inspection[]
  model?: ModelStatus
  health?: { status?: string }
  loading: boolean
  onOpenInspection: (record: Inspection) => void
  onNavigate: (page: "upload" | "history") => void
}) {
  const modelAvailable = model?.available === true || model?.status === "available"
  const total = stats?.total ?? 0
  const reviewed = stats?.reviewed ?? Math.max(0, total - (stats?.pending ?? 0))
  const reviewCoverage = total > 0 ? Math.min(100, Math.round((reviewed / total) * 100)) : 0
  return (
    <>
      <div className="page-heading">
        <div><div className="eyebrow">Quality operations</div><h1 className="page-title">Inspection overview</h1><p className="page-description">Monitor painted component quality and keep every decision traceable.</p></div>
        <div className="page-actions"><button className="button button-primary" onClick={() => onNavigate("upload")}><ImagePlus size={15} /> New inspection</button></div>
      </div>
      <section className="kpi-grid" aria-label="Inspection summary">
        {cards.map(({ key, label, note, icon: Icon }) => (
          <article className="kpi-card" key={key}><div className="kpi-top"><span>{label}</span><span className="kpi-icon"><Icon size={16} /></span></div><div className="kpi-value">{loading ? "—" : stats?.[key] ?? 0}</div><div className="kpi-foot">{note}</div></article>
        ))}
      </section>
      <div className="dashboard-grid">
        <section className="panel">
          <div className="panel-heading"><div><h2 className="panel-title">Recent inspections</h2><p className="panel-subtitle">Latest component activity from your inspection log</p></div><button className="inline-link" onClick={() => onNavigate("history")}>View history <ArrowRight size={13} /></button></div>
          {loading ? <div className="empty-state">Loading inspection records…</div> : inspections.length === 0 ? <div className="empty-state"><span className="empty-icon"><Factory size={18} /></span><strong>No inspections yet</strong><div>Upload a component image to create the first record.</div></div> : (
            <div className="table-wrap"><table className="data-table"><thead><tr><th>Inspection</th><th>Component</th><th>Date</th><th>Status</th><th></th></tr></thead><tbody>{inspections.slice(0, 6).map((record) => <tr key={record.inspection_id}><td className="id-cell">{record.inspection_id}</td><td>{record.component_name || record.component_id || "Component"}</td><td>{formatDate(record.upload_date)}</td><td><span className={statusClass(record.inspection_status)}>{record.inspection_status || "Pending Review"}</span></td><td><button className="row-button" onClick={() => onOpenInspection(record)}>Open</button></td></tr>)}</tbody></table></div>
          )}
        </section>
        <section className="panel health-panel">
          <div className="panel-heading"><div><h2 className="panel-title">System status</h2><p className="panel-subtitle">Live connection and model readiness</p></div><span className="kpi-icon"><Sparkles size={16} /></span></div>
          <div className="health-list"><div className="health-item"><span className="health-label">FastAPI backend</span><span className="health-value"><span className={`status-dot ${health?.status !== "healthy" ? "offline" : ""}`} />{health?.status === "healthy" ? "Connected" : "Unavailable"}</span></div><div className="health-item"><span className="health-label">Defect model</span><span className="health-value">{modelAvailable ? "Available" : "Not trained"}</span></div><div className="health-item"><span className="health-label">Image processing</span><span className="health-tag">Candidate regions enabled</span></div><div className="health-item"><span className="health-label">Human review</span><span className="health-tag">Final decision required</span></div></div>
          {!modelAvailable && <div className="notice" style={{ marginTop: 17 }}><Sparkles size={15} /><span>No trained model is connected. Candidate regions are image-processing hints, not AI predictions.</span></div>}
        </section>
      </div>
      <section className="coverage-panel" aria-label="Human review coverage">
        <div className="coverage-copy"><div><div className="eyebrow">Review throughput</div><h2 className="coverage-title">Human review coverage</h2><p className="panel-subtitle">Based on inspection records currently stored by the API.</p></div><div className="coverage-stat"><strong>{loading ? "—" : `${reviewCoverage}%`}</strong><span>{loading ? "Loading records" : `${reviewed} of ${total} reviewed`}</span></div></div>
        <div className="coverage-track" role="progressbar" aria-label="Reviewed inspections" aria-valuemin={0} aria-valuemax={total || 1} aria-valuenow={reviewed}><span style={{ width: `${reviewCoverage}%` }} /></div>
      </section>
    </>
  )
}
