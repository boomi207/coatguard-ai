"use client"

import { useState } from "react"
import { ArrowLeft, Check, LoaderCircle } from "lucide-react"
import { mutate } from "swr"
import { API, requestJson, type Inspection } from "@/lib/api"

export function ReviewWorkspace({ record, onBack, onSaved, notify }: { record: Inspection; onBack: () => void; onSaved: (record: Inspection) => void; notify: (message: string) => void }) {
  const [decision, setDecision] = useState(record.inspection_status === "Reviewed" ? record.inspector_decision || "Accepted" : "Accepted")
  const [correction, setCorrection] = useState(record.human_correction || "")
  const [notes, setNotes] = useState(record.inspector_notes || "")
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState("")

  async function save(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaving(true)
    setError("")
    try {
      const updated = await requestJson<Inspection>(`/inspections/${encodeURIComponent(record.inspection_id)}/review`, {
        method: "PUT", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ decision, human_correction: decision === "Corrected" ? correction || null : null, inspector_notes: notes }),
      })
      await mutate(`${API}/inspections?limit=100`)
      await mutate(`${API}/inspections/stats`)
      onSaved(updated)
      notify("Inspector decision saved.")
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Review could not be saved.") }
    finally { setSaving(false) }
  }

  return <>
    <div className="page-heading"><div><div className="eyebrow">Inspector workspace</div><h1 className="page-title">Human review</h1><p className="page-description">Record the final decision for {record.inspection_id}. This does not overwrite model output.</p></div><div className="page-actions"><button className="button" onClick={onBack}><ArrowLeft size={14} /> Back to inspection</button></div></div>
    {error && <div className="error-banner" role="alert">{error}</div>}
    <form className="panel" onSubmit={save} style={{ maxWidth: 760 }}><div className="panel-heading"><div><h2 className="panel-title">Inspector decision</h2><p className="panel-subtitle">The saved review remains distinct from any model prediction.</p></div></div><div className="form-grid"><div><label className="field-label" htmlFor="decision">Decision</label><select id="decision" className="field-select" value={decision} onChange={(event) => setDecision(event.target.value)}><option>Accepted</option><option>Rejected</option><option>Corrected</option></select></div>{decision === "Corrected" && <div><label className="field-label" htmlFor="correction">Corrected defect class</label><select id="correction" className="field-select" value={correction} onChange={(event) => setCorrection(event.target.value)} required><option value="">Select a defect class</option><option value="Clean (No Defect)">Clean (No Defect)</option><option value="Surface Scratches">Surface Scratches</option><option value="Paint Chips">Paint Chips</option><option value="Surface Scuffs">Surface Scuffs</option><option value="Mixed Surface Defects">Mixed Surface Defects</option></select><p className="help-text">Choose one of the defect classes supported by the existing API.</p></div>}<div className="notice">This review will be attributed to your signed-in inspector account.</div><div><label className="field-label" htmlFor="notes">Inspection notes</label><textarea id="notes" className="field-textarea" value={notes} maxLength={2000} onChange={(event) => setNotes(event.target.value)} placeholder="Add observations or context for the quality record" /></div><div className="notice">The backend validates decision values and stores inspector review separately from AI prediction fields.</div><div className="page-actions"><button type="button" className="button" onClick={onBack}>Cancel</button><button type="submit" className="button button-primary" disabled={saving}>{saving ? <><LoaderCircle size={14} /> Saving…</> : <><Check size={14} /> Save review</>}</button></div></div></form>
  </>
}
