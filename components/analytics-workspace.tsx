import { useMemo } from "react"
import useSWR from "swr"
import { Activity, CheckCircle2, ClipboardCheck, ShieldAlert } from "lucide-react"
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"
import { API, requestJson, type Inspection, type InspectionList, type InspectionStats, type ModelStatus } from "@/lib/api"

const fetcher = (url: string) => requestJson<InspectionList>(url)

export function AnalyticsWorkspace({ stats, model, health }: {
  stats?: InspectionStats
  model?: ModelStatus
  health?: { status?: string }
}) {
  const { data, error, isLoading } = useSWR<InspectionList>(`${API}/inspections?limit=500`, fetcher)
  const records: Inspection[] = data?.inspections ?? []
  const predictions = useMemo(() => {
    const counts = new Map<string, number>()
    for (const record of records) {
      const label = record.ai_prediction?.trim()
      if (label) counts.set(label, (counts.get(label) ?? 0) + 1)
    }
    return [...counts.entries()]
      .map(([label, count]) => ({ label, count }))
      .sort((left, right) => right.count - left.count || left.label.localeCompare(right.label))
      .slice(0, 10)
  }, [records])
  const confidenceValues = records
    .map((record) => record.ai_confidence)
    .filter((value): value is number => typeof value === "number" && Number.isFinite(value) && value >= 0 && value <= 1)
  const averageConfidence = confidenceValues.length
    ? confidenceValues.reduce((sum, value) => sum + value, 0) / confidenceValues.length
    : null
  const total = stats?.total ?? 0
  const disposition = [
    { label: "Awaiting review", value: stats?.pending ?? 0, className: "analytics-bar-pending" },
    { label: "Accepted", value: stats?.accepted ?? 0, className: "analytics-bar-accepted" },
    { label: "Rejected", value: stats?.rejected ?? 0, className: "analytics-bar-rejected" },
    { label: "Corrected", value: stats?.corrected ?? 0, className: "analytics-bar-corrected" },
  ]
  const modelAvailable = model?.available === true || model?.status === "available"

  return <>
    <div className="page-heading">
      <div><div className="eyebrow">Quality intelligence</div><h1 className="page-title">Analytics</h1><p className="page-description">Operational summaries and saved model output, sourced from the inspection API.</p></div>
    </div>
    <section className="kpi-grid analytics-kpi-grid" aria-label="Inspection analytics summary">
      <article className="kpi-card"><div className="kpi-top"><span>Total inspections</span><span className="kpi-icon"><ClipboardCheck size={16} /></span></div><div className="kpi-value">{stats ? stats.total : "—"}</div><div className="kpi-foot">Aggregate count from the API</div></article>
      <article className="kpi-card"><div className="kpi-top"><span>Reviewed</span><span className="kpi-icon"><Activity size={16} /></span></div><div className="kpi-value">{stats ? stats.reviewed : "—"}</div><div className="kpi-foot">Human decisions recorded</div></article>
      <article className="kpi-card"><div className="kpi-top"><span>Accepted</span><span className="kpi-icon"><CheckCircle2 size={16} /></span></div><div className="kpi-value">{stats ? stats.accepted : "—"}</div><div className="kpi-foot">Inspector-approved records</div></article>
      <article className="kpi-card"><div className="kpi-top"><span>Rejected</span><span className="kpi-icon"><ShieldAlert size={16} /></span></div><div className="kpi-value">{stats ? stats.rejected : "—"}</div><div className="kpi-foot">Inspector-rejected records</div></article>
    </section>
    <div className="analytics-grid">
      <section className="panel">
        <div className="panel-heading"><div><h2 className="panel-title">Saved model output</h2><p className="panel-subtitle">Recorded predictions by class; this chart does not infer new results.</p></div><span className={`pill ${modelAvailable ? "pill-green" : "pill-amber"}`}>{modelAvailable ? "Model available" : "Model unavailable"}</span></div>
        {error && <div className="error-banner" role="alert">Could not load inspection records for the model-output breakdown: {error.message}</div>}
        {isLoading ? <div className="empty-state">Loading saved model outputs…</div> : predictions.length ? <>
          <div className="chart-frame" role="img" aria-label="Bar chart of saved model predictions grouped by class">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={predictions} layout="vertical" margin={{ top: 4, right: 18, bottom: 4, left: 4 }}>
                <CartesianGrid horizontal={false} stroke="var(--color-border)" strokeDasharray="3 4" />
                <XAxis type="number" allowDecimals={false} tick={{ fill: "var(--color-muted)", fontSize: 10 }} axisLine={false} tickLine={false} />
                <YAxis type="category" dataKey="label" width={150} tick={{ fill: "var(--color-muted)", fontSize: 10 }} axisLine={false} tickLine={false} />
                <Tooltip cursor={{ fill: "rgba(70, 216, 255, 0.08)" }} contentStyle={{ background: "var(--color-card)", borderColor: "var(--color-border)", borderRadius: 10, color: "var(--color-foreground)" }} />
                <Bar dataKey="count" name="Saved predictions" fill="var(--color-brand)" radius={[0, 5, 5, 0]} maxBarSize={22} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className="panel-subtitle analytics-source">Distribution uses saved predictions from up to 500 records returned by the existing API. Summary totals above use the aggregate statistics endpoint.</p>
        </> : <div className="empty-state"><strong>No saved model predictions</strong><div>{modelAvailable ? "Run analysis on inspections to populate this view." : "The model endpoint reports unavailable, so no prediction data is shown."}</div></div>}
      </section>
      <section className="panel">
        <div className="panel-heading"><div><h2 className="panel-title">Review disposition</h2><p className="panel-subtitle">Current inspection counts by human review state.</p></div></div>
        {!stats ? <div className="empty-state">Statistics are not available yet.</div> : total === 0 ? <div className="empty-state">No inspection records to summarize.</div> : <div className="analytics-disposition">
          {disposition.map(({ label, value, className }) => <div className="analytics-disposition-row" key={label}><div className="analytics-disposition-label"><span>{label}</span><strong>{value}</strong></div><div className="analytics-track" role="progressbar" aria-label={`${label} share of inspections`} aria-valuemin={0} aria-valuemax={total} aria-valuenow={value}><span className={className} style={{ width: `${Math.min(100, (value / total) * 100)}%` }} /></div><div className="analytics-disposition-foot">{((value / total) * 100).toFixed(1)}% of all records</div></div>)}
        </div>}
      </section>
      <section className="panel analytics-confidence">
        <div className="panel-heading"><div><h2 className="panel-title">Confidence coverage</h2><p className="panel-subtitle">Only saved confidence values returned by the API are included.</p></div></div>
        <div className="confidence-summary"><strong>{averageConfidence === null ? "—" : `${(averageConfidence * 100).toFixed(1)}%`}</strong><span>Mean saved confidence</span></div>
        <p className="panel-subtitle">{confidenceValues.length ? `Calculated from ${confidenceValues.length} records in the current 500-record API sample.` : "No saved confidence values are available in the current API response."}</p>
      </section>
      <section className="panel analytics-model">
        <div className="panel-heading"><div><h2 className="panel-title">Model readiness</h2><p className="panel-subtitle">Status reported by the live model endpoint.</p></div></div>
        <div className="detail-list"><div className="detail-row"><span className="detail-key">Backend</span><span className="detail-value">{health?.status === "healthy" ? "Connected" : "Unavailable"}</span></div><div className="detail-row"><span className="detail-key">Model</span><span className="detail-value">{modelAvailable ? "Available" : model?.status || "Unavailable"}</span></div><div className="detail-row"><span className="detail-key">Version</span><span className="detail-value">{model?.version || model?.model_version || "—"}</span></div></div>
      </section>
    </div>
  </>
}
