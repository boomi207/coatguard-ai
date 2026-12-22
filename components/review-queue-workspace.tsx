import useSWR from "swr"
import { ArrowRight, ClipboardCheck } from "lucide-react"
import { API, formatDate, requestJson, statusClass, type Inspection, type InspectionList } from "@/lib/api"

const fetcher = (url: string) => requestJson<InspectionList>(url)

export function ReviewQueueWorkspace({ onReview }: { onReview: (record: Inspection) => void }) {
  const { data, error, isLoading } = useSWR<InspectionList>(`${API}/inspections?status=${encodeURIComponent("Pending Review")}&limit=100`, fetcher)
  const inspections = data?.inspections ?? []

  return <>
    <div className="page-heading"><div><div className="eyebrow">Inspector workspace</div><h1 className="page-title">Human review</h1><p className="page-description">Review pending records and record the final decision separately from any model output.</p></div></div>
    {error && <div className="error-banner" role="alert">{error.message}</div>}
    <section className="panel">
      <div className="panel-heading"><div><h2 className="panel-title">Pending inspections</h2><p className="panel-subtitle">Select a record to inspect its details and record a human decision.</p></div><span className="kpi-icon"><ClipboardCheck size={16} /></span></div>
      {isLoading ? <div className="empty-state">Loading pending inspections…</div> : inspections.length === 0 ? <div className="empty-state"><span className="empty-icon"><ClipboardCheck size={18} /></span><strong>Review queue is clear</strong><div>No pending inspections were returned by the API.</div></div> : <div className="table-wrap"><table className="data-table"><thead><tr><th>Inspection</th><th>Component</th><th>Uploaded</th><th>Saved model output</th><th>Status</th><th></th></tr></thead><tbody>{inspections.map((record) => <tr key={record.inspection_id}><td className="id-cell">{record.inspection_id}</td><td>{record.component_name || record.component_id || "Component"}</td><td>{formatDate(record.upload_date)}</td><td>{record.ai_prediction || "No prediction saved"}</td><td><span className={statusClass(record.inspection_status)}>{record.inspection_status || "Pending Review"}</span></td><td><button className="button button-quiet" onClick={() => onReview(record)}>Review <ArrowRight size={13} /></button></td></tr>)}</tbody></table></div>}
      <div className="panel-subtitle" style={{ marginTop: 12 }}>Showing up to 100 pending records returned by the inspection API.</div>
    </section>
  </>
}
