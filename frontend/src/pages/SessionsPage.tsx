import { CalendarPlus, CheckCheck } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { apiRequest, type ClassSession } from "../api/client";
import Panel from "../components/Panel";

export default function SessionsPage() {
  const [sessions, setSessions] = useState<ClassSession[]>([]);
  const [form, setForm] = useState({ course: "", group_name: "", starts_at: "", ends_at: "" });
  const [message, setMessage] = useState("");

  async function refresh() {
    try {
      setSessions(await apiRequest<ClassSession[]>("/sessions"));
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : "Could not load sessions.");
    }
  }

  useEffect(() => {
    void refresh();
  }, []);

  async function createSession(event: FormEvent) {
    event.preventDefault();
    try {
      await apiRequest<ClassSession>("/sessions", {
        method: "POST",
        body: JSON.stringify({
          course: form.course,
          group_name: form.group_name,
          starts_at: new Date(form.starts_at).toISOString(),
          ends_at: new Date(form.ends_at).toISOString(),
        }),
      });
      setForm({ course: "", group_name: "", starts_at: "", ends_at: "" });
      setMessage("Session created.");
      await refresh();
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : "Could not create session.");
    }
  }

  async function closeSession(id: string) {
    try {
      const result = await apiRequest<{ absent: number }>(`/sessions/${id}/close`, { method: "POST" });
      setMessage(`Session closed; ${result.absent} absent record(s) added.`);
      await refresh();
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : "Could not close session.");
    }
  }

  return (
    <div className="mx-auto max-w-[1200px] space-y-6 p-5 md:p-8">
      <div><p className="text-sm font-medium text-accent">Class scheduling</p><h1 className="mt-1 text-3xl font-semibold">Sessions</h1><p className="mt-2 text-sm text-muted">Set attendance windows; expired sessions are automatically closed.</p></div>
      {message && <p aria-live="polite" className="rounded-xl bg-blue-50 p-3 text-sm text-blue-800">{message}</p>}
      <Panel title="Create a session" subtitle="Attendance is marked present or late based on its start time.">
        <form onSubmit={createSession} className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          <Field label="Course" value={form.course} onChange={(course) => setForm({ ...form, course })} />
          <Field label="Class / department" value={form.group_name} onChange={(group_name) => setForm({ ...form, group_name })} />
          <Field label="Starts" type="datetime-local" value={form.starts_at} onChange={(starts_at) => setForm({ ...form, starts_at })} />
          <Field label="Ends" type="datetime-local" value={form.ends_at} onChange={(ends_at) => setForm({ ...form, ends_at })} />
          <button className="button-primary md:col-span-2 xl:col-span-4"><CalendarPlus size={16} />Create session</button>
        </form>
      </Panel>
      <Panel title="Upcoming and past sessions" subtitle={`${sessions.length} scheduled sessions`}>
        <div className="space-y-3">
          {sessions.map((session) => {
            const ended = new Date(session.ends_at).getTime() < Date.now();
            return (
              <div key={session.id} className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-100 p-4">
                <div><p className="font-medium">{session.course}</p><p className="mt-1 text-sm text-muted">{session.group_name} · {new Date(session.starts_at).toLocaleString()} – {new Date(session.ends_at).toLocaleTimeString()}</p></div>
                {ended && <button className="button-secondary" onClick={() => void closeSession(session.id)}><CheckCheck size={16} />Close and mark absent</button>}
              </div>
            );
          })}
          {!sessions.length && <p className="py-8 text-center text-sm text-muted">No sessions have been created.</p>}
        </div>
      </Panel>
    </div>
  );
}

function Field({
  label,
  type = "text",
  value,
  onChange,
}: {
  label: string;
  type?: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return <label className="text-sm font-medium">{label}<input required type={type} value={value} onChange={(event) => onChange(event.target.value)} className="field mt-2" /></label>;
}
