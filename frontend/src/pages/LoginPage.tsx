import { Activity, ArrowRight, ShieldCheck } from "lucide-react";
import { useState, type FormEvent } from "react";
import { apiRequest, saveToken } from "../api/client";

interface LoginPageProps {
  onSuccess: () => void;
}

export default function LoginPage({ onSuccess }: LoginPageProps) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const result = await apiRequest<{ access_token: string }>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      });
      saveToken(result.access_token);
      onSuccess();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Sign in failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="grid min-h-screen bg-white lg:grid-cols-[1.05fr_0.95fr]">
      <section className="grid-background hidden items-center justify-center bg-[#10214a] p-12 text-white lg:flex">
        <div className="max-w-lg">
          <div className="grid h-14 w-14 place-items-center rounded-2xl bg-white/10"><Activity size={28} /></div>
          <p className="mt-10 text-sm font-medium uppercase tracking-[0.2em] text-blue-200">Attendwise</p>
          <h1 className="mt-4 text-5xl font-semibold leading-tight">Attendance made present.</h1>
          <p className="mt-5 max-w-md leading-7 text-blue-100/70">A privacy-first workspace for class sessions, liveness checks, and reliable attendance reporting.</p>
          <div className="mt-12 flex items-center gap-3 text-sm text-blue-100"><ShieldCheck size={18} />Encrypted embeddings · Consent-led enrollment</div>
        </div>
      </section>
      <section className="flex items-center justify-center px-6 py-12">
        <form onSubmit={submit} className="w-full max-w-sm">
          <p className="text-sm font-medium text-accent">Welcome back</p>
          <h2 className="mt-2 text-3xl font-semibold tracking-tight">Sign in to your account</h2>
          <p className="mt-2 text-sm text-muted">Use your administrator or teacher credentials.</p>
          <label className="mt-8 block text-sm font-medium" htmlFor="username">Username</label>
          <input id="username" required autoComplete="username" value={username} onChange={(event) => setUsername(event.target.value)} className="field mt-2" />
          <label className="mt-5 block text-sm font-medium" htmlFor="password">Password</label>
          <input id="password" required type="password" autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} className="field mt-2" />
          {error && <p role="alert" className="mt-4 rounded-lg bg-rose-50 p-3 text-sm text-rose-700">{error}</p>}
          <button disabled={busy} className="button-primary mt-7 w-full justify-center">Continue <ArrowRight size={16} /></button>
          <p className="mt-6 text-center text-xs leading-5 text-muted">An administrator account must be created using the documented bootstrap command.</p>
        </form>
      </section>
    </main>
  );
}
