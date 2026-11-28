import { UserPlus } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { apiRequest, type Person } from "../api/client";
import Panel from "../components/Panel";
import WebcamEnrollment from "../components/WebcamEnrollment";

export default function PeoplePage() {
  const [people, setPeople] = useState<Person[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [form, setForm] = useState({ external_id: "", full_name: "", group_name: "" });
  const [consent, setConsent] = useState(false);
  const [message, setMessage] = useState("");

  async function refreshPeople() {
    try {
      const rows = await apiRequest<Person[]>("/people");
      setPeople(rows);
      if (!selectedId && rows.length) setSelectedId(rows[0].id);
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : "Could not load people.");
    }
  }

  useEffect(() => {
    void refreshPeople();
  }, []);

  async function createPerson(event: FormEvent) {
    event.preventDefault();
    if (!consent) {
      setMessage("Explicit consent is required before biometric enrollment.");
      return;
    }
    try {
      const person = await apiRequest<Person>("/people", {
        method: "POST",
        body: JSON.stringify({ ...form, consent_given: true }),
      });
      setPeople((current) => [...current, person]);
      setSelectedId(person.id);
      setForm({ external_id: "", full_name: "", group_name: "" });
      setConsent(false);
      setMessage("Person registered. Capture samples to complete enrollment.");
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : "Registration failed.");
    }
  }

  return (
    <div className="mx-auto max-w-[1300px] space-y-6 p-5 md:p-8">
      <div>
        <p className="text-sm font-medium text-accent">People directory</p>
        <h1 className="mt-1 text-3xl font-semibold">Consent-led enrollment</h1>
        <p className="mt-2 text-sm text-muted">Register people and enroll encrypted face embeddings with 5–10 webcam samples.</p>
      </div>
      {message && <p aria-live="polite" className="rounded-xl bg-blue-50 p-3 text-sm text-blue-800">{message}</p>}
      <div className="grid gap-6 xl:grid-cols-[0.8fr_1.2fr]">
        <Panel title="Register a person" subtitle="Consent is timestamped at registration.">
          <form onSubmit={createPerson} className="space-y-4">
            <FormField label="Student / employee ID" value={form.external_id} onChange={(value) => setForm({ ...form, external_id: value })} required />
            <FormField label="Full name" value={form.full_name} onChange={(value) => setForm({ ...form, full_name: value })} required />
            <FormField label="Class / department" value={form.group_name} onChange={(value) => setForm({ ...form, group_name: value })} required />
            <label className="flex items-start gap-3 rounded-xl bg-slate-50 p-3 text-sm leading-5 text-muted">
              <input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} className="mt-1 accent-accent" />
              I confirm the person has explicitly consented to biometric face recognition for attendance.
            </label>
            <button className="button-primary"><UserPlus size={16} />Register person</button>
          </form>
        </Panel>
        <Panel title="Capture face samples" subtitle="Frames are not retained unless raw-image storage is explicitly enabled.">
          {people.length ? (
            <>
              <label htmlFor="enroll-person" className="text-sm font-medium">Choose a registered person</label>
              <select id="enroll-person" value={selectedId} onChange={(event) => setSelectedId(event.target.value)} className="field mb-5 mt-2">
                {people.map((person) => <option value={person.id} key={person.id}>{person.full_name} · {person.external_id}</option>)}
              </select>
              {selectedId && <WebcamEnrollment key={selectedId} personId={selectedId} />}
            </>
          ) : <p className="rounded-xl bg-slate-50 p-5 text-sm text-muted">Register a consenting person to begin enrollment.</p>}
        </Panel>
      </div>
      <Panel title="Registered people" subtitle={`${people.length} records`}>
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {people.map((person) => (
            <button key={person.id} onClick={() => setSelectedId(person.id)} className={`rounded-xl border p-4 text-left ${selectedId === person.id ? "border-accent bg-blue-50/50" : "border-slate-100 hover:border-slate-300"}`}>
              <p className="font-medium">{person.full_name}</p>
              <p className="mt-1 text-sm text-muted">{person.external_id} · {person.group_name}</p>
              <p className="mt-3 text-xs text-emerald-700">Consent recorded {person.consent_at ? new Date(person.consent_at).toLocaleDateString() : ""}</p>
            </button>
          ))}
        </div>
      </Panel>
    </div>
  );
}

function FormField({
  label,
  value,
  onChange,
  required = false,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  required?: boolean;
}) {
  return (
    <label className="block text-sm font-medium">{label}
      <input required={required} value={value} onChange={(event) => onChange(event.target.value)} className="field mt-2" />
    </label>
  );
}
