import { Eraser, Save } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { apiRequest, type Person } from "../api/client";
import Panel from "../components/Panel";

interface AuditEntry {
  id: string;
  action: string;
  subject_id: string | null;
  created_at: string;
}

export default function PrivacyPage() {
  const [people, setPeople] = useState<Person[]>([]);
  const [audit, setAudit] = useState<AuditEntry[]>([]);
  const [retention, setRetention] = useState(365);
  const [message, setMessage] = useState("");

  async function refresh() {
    try {
      const [personRows, logRows, policy] = await Promise.all([
        apiRequest<Person[]>("/people"),
        apiRequest<AuditEntry[]>("/admin/audit"),
        apiRequest<{ retention_days: number }>("/privacy/retention"),
      ]);
      setPeople(personRows);
      setAudit(logRows);
      setRetention(policy.retention_days);
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : "Could not load privacy settings.");
    }
  }

  useEffect(() => {
    void refresh();
  }, []);

  async function saveRetention(event: FormEvent) {
    event.preventDefault();
    try {
      await apiRequest("/privacy/retention?retention_days=" + retention, { method: "PUT" });
      setMessage("Retention policy updated.");
      await refresh();
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : "Could not update retention.");
    }
  }

  async function erase(person: Person) {
    if (!window.confirm(`Permanently erase ${person.full_name}, biometrics, and attendance data?`)) return;
    try {
      await apiRequest(`/people/${person.id}`, { method: "DELETE" });
      setMessage(`${person.full_name} and associated data were erased.`);
      await refresh();
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : "Erasure failed.");
    }
  }

  async function deleteBiometrics(person: Person) {
    if (!window.confirm(`Delete all biometric data for ${person.full_name}?`)) return;
    try {
      await apiRequest(`/people/${person.id}/biometrics`, { method: "DELETE" });
      setMessage(`Biometric data for ${person.full_name} was deleted.`);
      await refresh();
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : "Biometric deletion failed.");
    }
  }

  return (
    <div className="mx-auto max-w-[1250px] space-y-6 p-5 md:p-8">
      <div><p className="text-sm font-medium text-accent">Data stewardship</p><h1 className="mt-1 text-3xl font-semibold">Privacy & audit</h1><p className="mt-2 text-sm text-muted">Manage retention, biometric deletion, and administrative activity.</p></div>
      {message && <p aria-live="polite" className="rounded-xl bg-blue-50 p-3 text-sm text-blue-800">{message}</p>}
      <Panel title="Retention policy" subtitle="Expired session attendance and biometric records are removed after the configured period.">
        <form onSubmit={saveRetention} className="flex flex-wrap items-end gap-3">
          <label className="text-sm font-medium">Retention period (days)<input type="number" min={1} max={3650} value={retention} onChange={(event) => setRetention(Number(event.target.value))} className="field mt-2 w-52" /></label>
          <button className="button-primary"><Save size={16} />Save policy</button>
        </form>
      </Panel>
      <Panel title="Personal data" subtitle="Erasure removes biometric vectors and attendance records.">
        <div className="space-y-3">
          {people.map((person) => (
            <div key={person.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-100 p-4">
              <div><p className="font-medium">{person.full_name}</p><p className="mt-1 text-sm text-muted">{person.external_id} · {person.group_name}</p></div>
              <div className="flex gap-2">
                <button className="button-secondary" onClick={() => void deleteBiometrics(person)}><Eraser size={15} />Delete biometrics</button>
                <button className="button-danger" onClick={() => void erase(person)}>Erase all data</button>
              </div>
            </div>
          ))}
          {!people.length && <p className="py-5 text-sm text-muted">No person records to manage.</p>}
        </div>
      </Panel>
      <Panel title="Audit log" subtitle="Recent administrative changes; biometric payloads are never logged.">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[500px] text-left text-sm">
            <thead className="border-b border-slate-100 text-xs uppercase text-muted"><tr><th className="pb-3">Action</th><th className="pb-3">Subject</th><th className="pb-3">Time</th></tr></thead>
            <tbody>{audit.map((entry) => <tr key={entry.id} className="border-b border-slate-50"><td className="py-3 font-medium">{entry.action}</td><td className="py-3 text-muted">{entry.subject_id ?? "—"}</td><td className="py-3 text-muted">{new Date(entry.created_at).toLocaleString()}</td></tr>)}</tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}
