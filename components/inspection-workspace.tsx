"use client"

import { useState } from "react"
import { ArrowLeft, Check, LoaderCircle, ScanLine, ShieldAlert, Sparkles } from "lucide-react"
import { mutate } from "swr"
import { API, formatDate, imageUrl, overlayUrl, requestJson, type AnalysisResult, type Inspection, type InspectionStats, statusClass } from "@/lib/api"

export function InspectionWorkspace({ record, onBack, onOpenReview, notify }: { record: Inspection; onBack: () => void; onOpenReview: () => void; notify: (message: string) => void }) {
  const [analysis, setAnalysis] = useState<AnalysisResult | null>(null)
  const [analyzing, setAnalyzing] = useState(false)
  const [showOverlay, setShowOverlay] = useState(false)
  const current = analysis?.inspection ?? record
  const prediction = analysis?.prediction

  async function analyze() {
    setAnalyzing(true)
    try {
      const result = await requestJson<AnalysisResult>(`/inspections/${encodeURIComponent(record.inspection_id)}/analyze`, { method: "POST" })
      setAnalysis(result)
      setShowOverlay(true)
      await mutate(`${API}/inspections/${encodeURIComponent(record.inspection_id)}`)
      await mutate(`${API}/inspections/stats`)
      notify("Analysis complete. Review the image-processing hints and model status below.")
    } catch (cause) { notify(cause instanceof Error ? cause.message : "Analysis could not be completed.") }
    finally { setAnalyzing(false) }
  }

  const regionCount = Number(analysis?.candidate_regions?.region_count ?? analysis?.candidate_regions?.count ?? (Array.isArray(analysis?.candidate_regions?.regions) ? analysis.candidate_regions.regions.length : 0))
  const modelAvailable = analysis?.model?.available === true || analysis?.model?.status === "available"

  return <>
    <div className="page-heading"><div><div className="eyebrow">Inspection result</div><h1 className="page-title">{current.component_name || current.component_id || "Component inspection"}</h1><p className="page-description">{current.inspection_id} · Uploaded {formatDate(current.upload_date)}</p></div><div className="page-actions"><button className="button" onClick={onBack}><ArrowLeft size={14} /> Back</button><button className="button button-primary" onClick={onOpenReview}><Check size={14} /> Human review</button></div></div>
    <div className="inspection-layout">
      <section className="panel"><div className="panel-heading"><div><h2 className="panel-title">Component image</h2><p className="panel-subtitle">{showOverlay ? "Candidate regions overlay" : "Original uploaded image"}</p></div><button className="button" onClick={() => setShowOverlay((value) => !value)} disabled={!analysis}>{showOverlay ? "Original" : "Show overlay"}</button></div><div className={`inspection-image-wrap ${analyzing ? "is-scanning" : ""}`} aria-busy={analyzing}><img className="inspection-image" src={showOverlay && analysis ? overlayUrl(record.inspection_id) : imageUrl(current.image_filename)} alt={showOverlay ? "Inspection image with numbered candidate region outlines" : `Uploaded image for ${current.component_name || current.component_id}`} />{analyzing && <div className="scan-overlay" role="status"><LoaderCircle size={14} className="spin" /> Analyzing image with available model and image-processing tools…</div>}</div>{analysis && <div className="notice" style={{ marginTop: 13 }}><ShieldAlert size={15} /><span>{regionCount} candidate region{regionCount === 1 ? "" : "s"} identified by image processing. These are visual hints, not confirmed defects.</span></div>}</section>
      <div style={{ display: "grid", gap: 14 }}>
        <section className="panel"><div className="panel-heading"><div><h2 className="panel-title">Analysis</h2><p className="panel-subtitle">Model output and image-processing results</p></div><Sparkles size={17} color="var(--color-brand)" /></div>
          <div className="detail-list"><div className="detail-row"><span className="detail-key">Inspection status</span><span className={statusClass(current.inspection_status)}>{current.inspection_status || "Pending Review"}</span></div><div className="detail-row"><span className="detail-key">Model status</span><span className="detail-value">{modelAvailable ? "Trained model available" : analysis ? "No trained model available" : "Not analyzed"}</span></div>{prediction && <><div className="detail-row"><span className="detail-key">Model prediction</span><span className="detail-value">{prediction.prediction}</span></div><div className="detail-row"><span className="detail-key">Model confidence</span><span className="detail-value">{(prediction.confidence * 100).toFixed(1)}%</span></div>{prediction.reliability_note && <div className="notice">{prediction.reliability_note}</div>}</>}{current.ai_prediction && !prediction && <div className="detail-row"><span className="detail-key">Saved model prediction</span><span className="detail-value">{current.ai_prediction} {current.ai_confidence != null && `· ${(current.ai_confidence * 100).toFixed(1)}%`}</span></div>}{analysis && <div className="detail-row"><span className="detail-key">Candidate regions</span><span className="detail-value">{regionCount}</span></div>}</div>
          <div style={{ marginTop: 15 }}>{!modelAvailable && <div className="notice" style={{ marginBottom: 12 }}><Sparkles size={14} /><span>{analysis ? "The API reports no trained model. No AI prediction was fabricated; regions are image-processing candidates." : "Run the existing analysis endpoint to check model readiness and find candidate regions."}</span></div>}<button className="button button-primary" onClick={analyze} disabled={analyzing}>{analyzing ? <><LoaderCircle size={14} /> Analyzing…</> : <><ScanLine size={14} /> {analysis ? "Run analysis again" : "Run inspection analysis"}</>}</button></div>
        </section>
        <section className="panel"><div className="panel-heading"><div><h2 className="panel-title">Human decision</h2><p className="panel-subtitle">Inspector outcome is recorded separately from AI.</p></div></div>{current.inspection_status === "Reviewed" ? <div className="detail-list"><div className="detail-row"><span className="detail-key">Decision</span><span className={statusClass(current.inspector_decision)}>{current.inspector_decision}</span></div><div className="detail-row"><span className="detail-key">Inspector</span><span className="detail-value">{current.inspector_name || "—"}</span></div>{current.human_correction && <div className="detail-row"><span className="detail-key">Correction</span><span className="detail-value">{current.human_correction}</span></div>}</div> : <p className="page-description" style={{ marginBottom: 13 }}>This inspection is awaiting inspector review.</p>}<button className="button" onClick={onOpenReview}>{current.inspection_status === "Reviewed" ? "Update review" : "Record decision"}</button></section>
      </div>
    </div>
  </>
}
