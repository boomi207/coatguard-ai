"use client"

import { useEffect, useRef, useState } from "react"
import { FileImage, ImagePlus, LoaderCircle, ShieldCheck, UploadCloud } from "lucide-react"
import { requestJson, uploadFile, type Inspection } from "@/lib/api"

export function UploadWorkspace({ onCreated, onBack }: { onCreated: (inspection: Inspection) => void; onBack: () => void }) {
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<string | null>(null)
  const [componentId, setComponentId] = useState("")
  const [componentName, setComponentName] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [dragging, setDragging] = useState(false)
  const [uploadPercent, setUploadPercent] = useState<number | null>(null)
  const [stage, setStage] = useState<"upload" | "creating" | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (!preview) return
    return () => URL.revokeObjectURL(preview)
  }, [preview])

  function selectFile(next: File | undefined) {
    setError("")
    if (!next) return
    if (!/\.(jpe?g|png)$/i.test(next.name)) { setFile(null); setPreview(null); setError("Choose a JPG, JPEG or PNG image."); return }
    if (next.size > 10 * 1024 * 1024) { setFile(null); setPreview(null); setError("Image size must be 10 MB or less."); return }
    setFile(next)
    setPreview(URL.createObjectURL(next))
  }

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!file) { setError("Select an image before continuing."); return }
    setBusy(true)
    setError("")
    setStage("upload")
    setUploadPercent(null)
    try {
      const uploaded = await uploadFile(file, setUploadPercent)
      setStage("creating")
      const inspection = await requestJson<Inspection>("/inspections", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ image_filename: uploaded.filename, component_id: componentId, component_name: componentName, original_filename: uploaded.original_filename }),
      })
      onCreated(inspection)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not create this inspection.")
    } finally { setBusy(false); setStage(null) }
  }

  return <>
    <div className="page-heading"><div><div className="eyebrow">Inspection workspace</div><h1 className="page-title">New inspection</h1><p className="page-description">Upload a painted component image to create an inspection record.</p></div><div className="page-actions"><button className="button" onClick={onBack}>Cancel</button></div></div>
    {error && <div className="error-banner" role="alert">{error}</div>}
    <form onSubmit={submit} aria-busy={busy}>
      <div className="upload-layout">
        <section className="panel">
          <div className="panel-heading"><div><h2 className="panel-title">Component image</h2><p className="panel-subtitle">JPG or PNG · up to 10 MB</p></div><FileImage size={18} color="var(--color-brand)" /></div>
          <div className={`dropzone ${dragging ? "dragging" : ""}`} onDragOver={(event) => { event.preventDefault(); setDragging(true) }} onDragLeave={() => setDragging(false)} onDrop={(event) => { event.preventDefault(); setDragging(false); selectFile(event.dataTransfer.files[0]) }}>
            {preview ? <div className="dropzone-content"><img className="upload-preview" src={preview} alt="Selected painted component preview" /><p className="drop-copy" style={{ marginTop: 10 }}>{file?.name} · {((file?.size ?? 0) / 1024 / 1024).toFixed(2)} MB</p><button type="button" className="button" onClick={() => inputRef.current?.click()}>Replace image</button></div> : <div className="dropzone-content"><span className="upload-icon"><UploadCloud size={22} /></span><p className="drop-title">Drop your component image here</p><p className="drop-copy">or choose a file from your device</p><button type="button" className="button" onClick={() => inputRef.current?.click()}><ImagePlus size={14} /> Browse image</button><p className="help-text" style={{ marginTop: 12 }}>JPG and PNG images are validated by the existing API.</p></div>}
            <input ref={inputRef} className="sr-only" aria-label="Choose component image" type="file" accept="image/jpeg,image/png,.jpg,.jpeg,.png" onChange={(event) => { selectFile(event.target.files?.[0]); event.currentTarget.value = "" }} />
          </div>
        </section>
        <section className="panel">
          <div className="panel-heading"><div><h2 className="panel-title">Inspection details</h2><p className="panel-subtitle">Optional metadata helps your team find records.</p></div></div>
          <div className="form-grid"><div><label className="field-label" htmlFor="component-id">Component ID <span style={{ color: "#74838b", fontWeight: 400 }}>optional</span></label><input id="component-id" className="field-input" value={componentId} maxLength={60} onChange={(event) => setComponentId(event.target.value)} placeholder="e.g. CMP-1048" /></div><div><label className="field-label" htmlFor="component-name">Part description <span style={{ color: "#74838b", fontWeight: 400 }}>optional</span></label><input id="component-name" className="field-input" value={componentName} maxLength={120} onChange={(event) => setComponentName(event.target.value)} placeholder="e.g. Front door panel" /></div><div className="notice"><ShieldCheck size={15} /><span>Image content and size are validated by the existing FastAPI service. AI predictions are only shown when a real trained model is available.</span></div>{busy && <div className="upload-progress" aria-live="polite"><div className="upload-progress-track" role="progressbar" aria-label="Image upload progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={stage === "creating" ? 100 : uploadPercent ?? undefined}><span className={`upload-progress-fill ${uploadPercent === null && stage === "upload" ? "is-indeterminate" : ""}`} style={stage === "creating" ? { width: "100%" } : uploadPercent === null ? undefined : { width: `${uploadPercent}%` }} /></div><span>{stage === "creating" ? "Saving inspection record…" : uploadPercent === null ? "Preparing image upload…" : `Uploading image · ${uploadPercent}%`}</span></div>}<button type="submit" className="button button-primary" disabled={!file || busy}>{busy ? <><LoaderCircle size={15} className="spin" /> {stage === "creating" ? "Saving inspection…" : "Uploading image…"}</> : "Continue to inspection"}</button></div>
        </section>
      </div>
    </form>
  </>
}
