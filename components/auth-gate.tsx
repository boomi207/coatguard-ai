import { useEffect, useState } from "react"
import useSWR, { mutate } from "swr"
import { Shield, LoaderCircle, LogIn, UserPlus } from "lucide-react"
import { API, requestJson, setUnauthorizedHandler, type InspectorAccount } from "@/lib/api"
import { DashboardShell } from "@/components/dashboard-shell"

type AuthUser = Pick<InspectorAccount, "id" | "email" | "display_name" | "role">
type AuthStatus = { needs_setup: boolean }
type AuthResponse = { user: AuthUser }
const fetcher = <T,>(url: string) => requestJson<T>(url)

export function AuthGate() {
  const { data: status, error: statusError, isLoading: loadingStatus } = useSWR<AuthStatus>(`${API}/auth/status`, fetcher)
  const { data: session, error: sessionError, isLoading: loadingSession } = useSWR<AuthResponse>(`${API}/auth/me`, fetcher, { shouldRetryOnError: false })
  const [mode, setMode] = useState<"login" | "setup">("login")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")
  const [signedOut, setSignedOut] = useState(false)

  useEffect(() => {
    setUnauthorizedHandler(() => {
      setSignedOut(true)
      void mutate(`${API}/auth/me`, undefined, { revalidate: false })
    })
    return () => setUnauthorizedHandler(null)
  }, [])

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError("")
    setNotice("")
    const form = new FormData(event.currentTarget)
    const payload = {
      email: String(form.get("email") ?? "").trim(),
      password: String(form.get("password") ?? ""),
      ...(mode === "setup" ? { display_name: String(form.get("display_name") ?? "").trim() } : {}),
    }
    try {
      await requestJson<AuthResponse>(mode === "setup" ? "/auth/signup" : "/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      })
      setSignedOut(false)
      await Promise.all([mutate(`${API}/auth/me`), mutate(`${API}/auth/status`)])
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Sign-in could not be completed.")
    } finally {
      setBusy(false)
    }
  }

  async function logout() {
    try {
      await requestJson<void>("/auth/logout", { method: "POST" })
    } catch {}
    setSignedOut(true)
    await mutate(`${API}/auth/me`, undefined, { revalidate: false })
    await mutate(`${API}/auth/status`)
  }

  if (session?.user && !signedOut) return <DashboardShell user={session.user} onLogout={logout} />

  const loading = loadingStatus || loadingSession
  if (loading) return <main className="auth-screen"><div className="auth-loading" role="status"><LoaderCircle className="spin" size={20} /> Checking inspector access…</div></main>
  if (statusError) return <main className="auth-screen"><section className="auth-card"><div className="auth-brand"><span className="brand-mark"><Shield size={21} /></span><span>CoatGuard AI</span></div><h1>Inspector access</h1><p className="auth-copy">The authentication service is unavailable. Confirm the updated CoatGuard FastAPI backend is running.</p><button className="button button-primary" onClick={() => { void mutate(`${API}/auth/status`); void mutate(`${API}/auth/me`) }}>Retry connection</button></section></main>

  const canSetup = status?.needs_setup === true
  const selectedMode = canSetup ? mode : "login"
  return <main className="auth-screen"><section className="auth-card" aria-labelledby="auth-title">
    <div className="auth-brand"><span className="brand-mark"><Shield size={21} /></span><span>CoatGuard AI</span></div>
    <div className="eyebrow">Inspector workspace</div>
    <h1 id="auth-title">{selectedMode === "setup" ? "Create administrator" : "Sign in"}</h1>
    <p className="auth-copy">{selectedMode === "setup" ? "Set up the first account. This account will administer inspector access." : "Sign in with your inspector account to access inspections and reviews."}</p>
    {error && <div className="error-banner" role="alert">{error}</div>}
    {notice && <div className="notice" role="status">{notice}</div>}
    <form className="form-grid auth-form" onSubmit={submit}>
      {selectedMode === "setup" && <div><label className="field-label" htmlFor="display_name">Full name</label><input id="display_name" name="display_name" className="field-input" autoComplete="name" maxLength={80} required /></div>}
      <div><label className="field-label" htmlFor="email">Work email</label><input id="email" name="email" className="field-input" type="email" autoComplete="username" maxLength={254} required /></div>
      <div><label className="field-label" htmlFor="password">Password</label><input id="password" name="password" className="field-input" type="password" autoComplete={selectedMode === "setup" ? "new-password" : "current-password"} minLength={selectedMode === "setup" ? 12 : 1} maxLength={128} required />{selectedMode === "setup" && <p className="help-text">Use at least 12 characters.</p>}</div>
      <button className="button button-primary auth-submit" type="submit" disabled={busy}>{busy ? <LoaderCircle className="spin" size={15} /> : selectedMode === "setup" ? <UserPlus size={15} /> : <LogIn size={15} />}{selectedMode === "setup" ? "Create administrator account" : "Sign in"}</button>
    </form>
    {canSetup && <button className="auth-switch" type="button" onClick={() => { setMode(selectedMode === "setup" ? "login" : "setup"); setError("") }}>{selectedMode === "setup" ? "Already configured? Sign in" : "First time here? Set up administrator"}</button>}
    {!canSetup && sessionError?.message.includes("Authentication required") && <p className="auth-footnote">New inspector accounts are created by an administrator.</p>}
  </section></main>
}
