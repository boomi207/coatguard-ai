import { useState } from "react"
import useSWR, { mutate } from "swr"
import { Activity, Check, CircleHelp, Eye, EyeOff, KeyRound, LoaderCircle, RefreshCw, ShieldAlert, UserPlus } from "lucide-react"
import { API, requestJson, type InspectionStats, type InspectorAccount, type ModelStatus } from "@/lib/api"
import { PASSWORD_RESET_MAX_LENGTH, PASSWORD_RESET_MIN_LENGTH, buildPasswordResetPayload, passwordResetError } from "@/lib/password-reset"

export function SettingsWorkspace({ user, health, model, stats, loadingHealth, loadingModel, onRefresh }: {
  user: Pick<InspectorAccount, "id" | "email" | "display_name" | "role">
  health?: { status?: string }
  model?: ModelStatus
  stats?: InspectionStats
  loadingHealth: boolean
  loadingModel: boolean
  onRefresh: () => Promise<void>
}) {
  const [refreshing, setRefreshing] = useState(false)
  const [refreshError, setRefreshError] = useState("")
  const [accountError, setAccountError] = useState("")
  const [accountNotice, setAccountNotice] = useState("")
  const [creatingAccount, setCreatingAccount] = useState(false)
  const [resetting, setResetting] = useState(false)
  const [resetError, setResetError] = useState("")
  const [resetNotice, setResetNotice] = useState("")
  const [showResetPasswords, setShowResetPasswords] = useState(false)
  const { data: accountData } = useSWR<{ inspectors: InspectorAccount[] }>(user.role === "admin" ? `${API}/auth/inspectors` : null, (url: string) => requestJson<{ inspectors: InspectorAccount[] }>(url))
  const resetTargets = (accountData?.inspectors ?? []).filter((account) => account.active === 1 && account.email.toLowerCase() !== user.email.toLowerCase())
  const apiAvailable = health?.status === "healthy"
  const modelAvailable = model?.available === true || model?.status === "available"

  async function refreshStatus() {
    setRefreshing(true)
    setRefreshError("")
    try { await onRefresh() } catch { setRefreshError("Some status requests could not be refreshed.") } finally { setRefreshing(false) }
  }

  async function createInspector(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setCreatingAccount(true)
    setAccountError("")
    setAccountNotice("")
    const formElement = event.currentTarget
    const form = new FormData(formElement)
    try {
      await requestJson("/auth/inspectors", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ display_name: form.get("new_display_name"), email: form.get("new_email"), password: form.get("new_password") }),
      })
      formElement.reset()
      setAccountNotice("Inspector account created.")
      await mutate(`${API}/auth/inspectors`)
    } catch (cause) { setAccountError(cause instanceof Error ? cause.message : "Inspector account could not be created.") }
    finally { setCreatingAccount(false) }
  }

  async function resetPassword(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (resetting) return
    setResetError("")
    setResetNotice("")
    const formElement = event.currentTarget
    const form = new FormData(formElement)
    const email = String(form.get("reset_target") ?? "").trim()
    const newPassword = String(form.get("reset_new_password") ?? "")
    const confirmPassword = String(form.get("reset_confirm_password") ?? "")
    const validationError = passwordResetError(newPassword, confirmPassword)
    if (validationError) {
      setResetError(validationError)
      return
    }
    if (!email) {
      setResetError("Select a user account.")
      return
    }
    setResetting(true)
    try {
      await requestJson("/auth/reset-password", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(buildPasswordResetPayload(email, newPassword)),
      })
      formElement.reset()
      setShowResetPasswords(false)
      setResetNotice("Password reset successfully. The selected user's existing sessions were signed out.")
      await mutate(`${API}/auth/inspectors`)
    } catch (cause) {
      setResetError(cause instanceof Error ? cause.message : "Password reset could not be completed.")
    } finally {
      setResetting(false)
    }
  }

  return <>
    <div className="page-heading"><div><div className="eyebrow">Workspace configuration</div><h1 className="page-title">Settings</h1><p className="page-description">Connection and model information reported by the current CoatGuard deployment.</p></div><div className="page-actions"><button className="button" onClick={refreshStatus} disabled={refreshing}><RefreshCw size={14} className={refreshing ? "spin" : ""} /> Refresh status</button></div></div>
    {refreshError && <div className="error-banner" role="alert">{refreshError}</div>}
    <div className="settings-grid">
      <section className="panel settings-panel">
        <div className="panel-heading"><div><h2 className="panel-title">API connection</h2><p className="panel-subtitle">The frontend communicates through the same-origin backend proxy.</p></div><span className={`kpi-icon ${apiAvailable ? "settings-icon-good" : "settings-icon-warn"}`}>{apiAvailable ? <Check size={16} /> : <Activity size={16} />}</span></div>
        <div className="detail-list"><div className="detail-row"><span className="detail-key">Service status</span><span className="detail-value">{loadingHealth ? "Checking…" : apiAvailable ? "Connected" : "Unavailable"}</span></div><div className="detail-row"><span className="detail-key">Frontend route</span><span className="detail-value id-cell">/api/backend</span></div><div className="detail-row"><span className="detail-key">Recorded inspections</span><span className="detail-value">{stats?.total ?? "—"}</span></div></div>
        <div className="notice settings-note"><CircleHelp size={15} /><span>For local development, Vite proxies this route to the local FastAPI service. For deployment, configure the server-side <code>COATGUARD_API_URL</code> environment variable with the deployed backend origin.</span></div>
      </section>
      <section className="panel settings-panel">
        <div className="panel-heading"><div><h2 className="panel-title">AI model status</h2><p className="panel-subtitle">Availability is read from the existing model-status endpoint.</p></div><span className={`pill ${modelAvailable ? "pill-green" : "pill-amber"}`}>{loadingModel ? "Checking" : modelAvailable ? "Available" : "Unavailable"}</span></div>
        <div className="detail-list"><div className="detail-row"><span className="detail-key">Status</span><span className="detail-value">{loadingModel ? "Checking…" : modelAvailable ? "Ready" : model?.status || "Not reported"}</span></div><div className="detail-row"><span className="detail-key">Version</span><span className="detail-value">{model?.version || model?.model_version || "—"}</span></div>{(model?.reason || model?.message) && <div className="detail-row"><span className="detail-key">Details</span><span className="detail-value">{model.reason || model.message}</span></div>}</div>
        {!modelAvailable && <div className="notice settings-note"><ShieldAlert size={15} /><span>No AI predictions are displayed unless the backend reports a real model result. Upload and review features remain available independently.</span></div>}
      </section>
      <section className="panel settings-panel">
        <div className="panel-heading"><div><h2 className="panel-title">Inspector account</h2><p className="panel-subtitle">Reviews are attributed to this authenticated identity.</p></div><span className="pill pill-green">{user.role}</span></div>
        <div className="profile-state"><span className="profile-mark">{user.display_name.split(/\s+/).map((part) => part[0]).join("").slice(0, 2).toUpperCase()}</span><div><strong>{user.display_name}</strong><span>{user.email}</span></div></div>
        {user.role === "admin" ? <div className="account-admin">
          <div className="detail-row"><strong className="panel-title">Manage inspectors</strong><span className="detail-value">{accountData?.inspectors.length ?? 0} accounts</span></div>
          <div className="inspector-list">{accountData?.inspectors.map((account) => <div className="inspector-row" key={account.id}><span><strong>{account.display_name}</strong><small>{account.email}</small></span><span className="pill">{account.role}</span></div>)}</div>
          <form className="form-grid account-form" onSubmit={createInspector}>
            <div className="detail-row"><strong className="panel-title">Create inspector</strong></div>
            {accountError && <div className="error-banner" role="alert">{accountError}</div>}
            {accountNotice && <div className="notice" role="status">{accountNotice}</div>}
            <div><label className="field-label" htmlFor="new_display_name">Full name</label><input id="new_display_name" name="new_display_name" className="field-input" maxLength={80} required /></div>
            <div><label className="field-label" htmlFor="new_email">Work email</label><input id="new_email" name="new_email" className="field-input" type="email" maxLength={254} required /></div>
            <div><label className="field-label" htmlFor="new_password">Initial password</label><input id="new_password" name="new_password" className="field-input" type="password" minLength={12} maxLength={128} required /><p className="help-text">Share this via a secure channel.</p></div>
            <button className="button button-primary" type="submit" disabled={creatingAccount}>{creatingAccount ? <LoaderCircle className="spin" size={14} /> : <UserPlus size={14} />} Create inspector account</button>
          </form>
          <div className="detail-row"><strong className="panel-title">Reset password</strong><span className="detail-value">Target user's existing sessions will be signed out.</span></div>
          {resetError && <div className="error-banner" role="alert">{resetError}</div>}
          {resetNotice && <div className="notice" role="status">{resetNotice}</div>}
          <form className="form-grid account-form" onSubmit={resetPassword}>
            <div><label className="field-label" htmlFor="reset_target">User account</label><select id="reset_target" name="reset_target" className="field-input" defaultValue="" required><option value="" disabled>Select a user</option>{resetTargets.map((account) => <option key={account.id} value={account.email}>{account.display_name} — {account.email}</option>)}</select></div>
            <div><label className="field-label" htmlFor="reset_new_password">New password</label><input id="reset_new_password" name="reset_new_password" className="field-input" type={showResetPasswords ? "text" : "password"} minLength={PASSWORD_RESET_MIN_LENGTH} maxLength={PASSWORD_RESET_MAX_LENGTH} autoComplete="new-password" required /></div>
            <div><label className="field-label" htmlFor="reset_confirm_password">Confirm new password</label><input id="reset_confirm_password" name="reset_confirm_password" className="field-input" type={showResetPasswords ? "text" : "password"} minLength={PASSWORD_RESET_MIN_LENGTH} maxLength={PASSWORD_RESET_MAX_LENGTH} autoComplete="new-password" required /></div>
            <label className="field-label" htmlFor="show_reset_passwords"><input id="show_reset_passwords" type="checkbox" checked={showResetPasswords} onChange={(event) => setShowResetPasswords(event.target.checked)} /> Show passwords</label>
            <button className="button button-primary" type="submit" disabled={resetting || resetTargets.length === 0}>{resetting ? <LoaderCircle className="spin" size={14} /> : <KeyRound size={14} />} Reset password</button>
            <p className="help-text">Use at least {PASSWORD_RESET_MIN_LENGTH} characters. Passwords are not displayed or logged.</p>
          </form>
        </div> : <div className="notice settings-note"><CircleHelp size={15} /><span>Only an administrator can create additional inspector accounts.</span></div>}
      </section>
      <section className="panel settings-panel">
        <div className="panel-heading"><div><h2 className="panel-title">Application</h2><p className="panel-subtitle">Frontend and service boundaries.</p></div></div>
        <div className="detail-list"><div className="detail-row"><span className="detail-key">Product</span><span className="detail-value">CoatGuard AI</span></div><div className="detail-row"><span className="detail-key">Client</span><span className="detail-value">React + Vite</span></div><div className="detail-row"><span className="detail-key">Review workflow</span><span className="detail-value">Human decision stored separately</span></div></div>
      </section>
    </div>
  </>
}
