"use client"

import { useState } from "react"
import { Search, SlidersHorizontal, Trash2 } from "lucide-react"
import useSWR, { mutate } from "swr"
import { API, formatDate, requestJson, statusClass, type InspectionList, type Inspection } from "@/lib/api"

const PAGE_SIZE = 25
const fetcher = (url: string) => requestJson<InspectionList>(url)
const classesFetcher = (url: string) => requestJson<{ defect_classes: string[] }>(url)

export function HistoryWorkspace({ onOpen, notify, onDeleted }: { onOpen: (record: Inspection) => void; notify: (message: string) => void; onDeleted: (inspectionId: string) => void }) {
  const [search, setSearch] = useState("")
  const [status, setStatus] = useState("")
  const [decision, setDecision] = useState("")
  const [defect, setDefect] = useState("")
  const [page, setPage] = useState(0)
  const [deletingId, setDeletingId] = useState<string | null>(null)
  const { data: classData } = useSWR(`${API}/classes`, classesFetcher)
  const params = new URLSearchParams({ limit: String(PAGE_SIZE + 1), offset: String(page * PAGE_SIZE) })
  if (search.trim()) params.set("search", search.trim())
  if (status) params.set("status", status)
  if (decision) params.set("decision", decision)
  if (defect) params.set("defect", defect)
  const url = `${API}/inspections?${params.toString()}`
  const { data, error, isLoading } = useSWR<InspectionList>(url, fetcher)

  async function deleteRecord(record: Inspection) {
    const confirmed = window.confirm(`Delete inspection ${record.inspection_id}? The inspection record will be removed, but its uploaded image remains stored.`)
    if (!confirmed) return
    setDeletingId(record.inspection_id)
    try {
      await requestJson<{ status?: string }>(`/inspections/${encodeURIComponent(record.inspection_id)}`, { method: "DELETE" })
      onDeleted(record.inspection_id)
      notify("Inspection record deleted. Its uploaded image remains stored.")
      if (page > 0 && (data?.inspections.length ?? 0) <= 1) setPage((current) => Math.max(0, current - 1))
      else await mutate(url)
      await Promise.all([mutate(`${API}/inspections/stats`), mutate(`${API}/inspections?limit=100`), mutate(`${API}/inspections?limit=500`)])
    } catch (cause) {
      notify(cause instanceof Error ? cause.message : "Inspection could not be deleted.")
    } finally { setDeletingId(null) }
  }

  return <>
    <div className="page-heading"><div><div className="eyebrow">Quality records</div><h1 className="page-title">Inspection history</h1><p className="page-description">Search and filter saved inspection records and inspector outcomes.</p></div></div>
    {error && <div className="error-banner" role="alert">{error.message}</div>}
    <section className="panel" aria-busy={Boolean(deletingId)}><div className="filter-bar"><label className="search-wrap"><Search size={15} /><input className="field-input search-input" aria-label="Search inspections" placeholder="Search ID, component, filename, notes…" value={search} onChange={(event) => { setSearch(event.target.value); setPage(0) }} /></label><SlidersHorizontal size={15} color="var(--color-muted)" /><select className="field-select" aria-label="Filter by inspection status" value={status} onChange={(event) => { setStatus(event.target.value); setPage(0) }} style={{ width: 155 }}><option value="">All statuses</option><option value="Pending Review">Pending review</option><option value="Reviewed">Reviewed</option></select><select className="field-select" aria-label="Filter by inspector decision" value={decision} onChange={(event) => { setDecision(event.target.value); setPage(0) }} style={{ width: 155 }}><option value="">All decisions</option><option value="Accepted">Accepted</option><option value="Rejected">Rejected</option><option value="Corrected">Corrected</option></select><select className="field-select" aria-label="Filter by defect class" value={defect} onChange={(event) => { setDefect(event.target.value); setPage(0) }} style={{ width: 190 }}><option value="">All defect classes</option>{classData?.defect_classes.map((name) => <option value={name} key={name}>{name}</option>)}</select></div>
      <div className="table-wrap"><table className="data-table"><thead><tr><th>Inspection</th><th>Component</th><th>Uploaded</th><th>AI result</th><th>Inspector decision</th><th>Status</th><th>Actions</th></tr></thead><tbody>{data?.inspections.slice(0, PAGE_SIZE).map((record) => <tr className="history-row" key={record.inspection_id}><td className="id-cell">{record.inspection_id}</td><td>{record.component_name || record.component_id || "Component"}</td><td>{formatDate(record.upload_date)}</td><td>{record.ai_prediction || "—"}</td><td>{record.inspector_decision || "—"}</td><td><span className={statusClass(record.inspection_status)}>{record.inspection_status || "Pending Review"}</span></td><td><div className="history-actions"><button className="row-button" onClick={() => onOpen(record)}>Open</button><button className="row-button delete-button" disabled={Boolean(deletingId)} aria-label={`Delete inspection ${record.inspection_id}`} onClick={() => void deleteRecord(record)}><Trash2 size={14} /><span className="sr-only">Delete inspection</span></button></div></td></tr>)}</tbody></table>{isLoading && <div className="empty-state">Loading records…</div>}{!isLoading && !error && data?.inspections.length === 0 && <div className="empty-state">No inspections match those filters.</div>}</div>
      <div className="history-footer"><span className="panel-subtitle">Showing {Math.min(data?.inspections.length ?? 0, PAGE_SIZE)} records · Page {page + 1}</span><div className="page-actions"><button className="button" onClick={() => setPage((current) => Math.max(0, current - 1))} disabled={page === 0 || isLoading}>Previous</button><button className="button" onClick={() => setPage((current) => current + 1)} disabled={isLoading || (data?.inspections.length ?? 0) <= PAGE_SIZE}>Next</button></div></div>
    </section>
  </>
}
