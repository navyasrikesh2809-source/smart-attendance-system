import { useMemo, useState } from "react";
import type { AttendanceRecord, ClassSession, Person } from "../api/client";
import Panel from "./Panel";

interface AttendanceTableProps {
  records: AttendanceRecord[];
  people: Person[];
  sessions: ClassSession[];
}

export default function AttendanceTable({
  records,
  people,
  sessions,
}: AttendanceTableProps) {
  const [group, setGroup] = useState("");
  const [person, setPerson] = useState("");
  const [date, setDate] = useState("");
  const peopleById = useMemo(() => new Map(people.map((item) => [item.id, item])), [people]);
  const sessionsById = useMemo(
    () => new Map(sessions.map((item) => [item.id, item])),
    [sessions],
  );
  const visible = records.filter((row) => {
    const linkedPerson = peopleById.get(row.person_id);
    return (
      (!group || linkedPerson?.group_name === group) &&
      (!person || row.person_id === person) &&
      (!date || row.marked_at.slice(0, 10) === date)
    );
  });
  const groups = [...new Set(people.map((item) => item.group_name))];
  return (
    <Panel title="Recent attendance" subtitle={`${visible.length} records match your filters`}>
      <div className="mb-4 grid gap-2 sm:grid-cols-3">
        <select value={group} onChange={(event) => setGroup(event.target.value)} className="field">
          <option value="">All classes / departments</option>
          {groups.map((item) => <option key={item}>{item}</option>)}
        </select>
        <select value={person} onChange={(event) => setPerson(event.target.value)} className="field">
          <option value="">All people</option>
          {people.map((item) => <option value={item.id} key={item.id}>{item.full_name}</option>)}
        </select>
        <input aria-label="Filter by date" type="date" value={date} onChange={(event) => setDate(event.target.value)} className="field" />
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[690px] text-left text-sm">
          <thead className="border-b border-slate-100 text-xs uppercase tracking-wide text-muted">
            <tr>
              <th className="pb-3 font-medium">Person</th>
              <th className="pb-3 font-medium">Class</th>
              <th className="pb-3 font-medium">Session</th>
              <th className="pb-3 font-medium">Marked</th>
              <th className="pb-3 font-medium">Confidence</th>
              <th className="pb-3 font-medium">Status</th>
            </tr>
          </thead>
          <tbody>
            {visible.map((row) => {
              const linkedPerson = peopleById.get(row.person_id);
              const linkedSession = sessionsById.get(row.session_id);
              return (
                <tr key={row.id} className="border-b border-slate-50 last:border-0">
                  <td className="py-3 font-medium text-ink">{linkedPerson?.full_name ?? "Erased person"}</td>
                  <td className="py-3 text-muted">{linkedPerson?.group_name ?? "—"}</td>
                  <td className="py-3 text-muted">{linkedSession?.course ?? "—"}</td>
                  <td className="py-3 text-muted">{new Date(row.marked_at).toLocaleString()}</td>
                  <td className="py-3 text-muted">{Math.round(row.confidence * 100)}%</td>
                  <td className="py-3"><StatusBadge status={row.status} /></td>
                </tr>
              );
            })}
            {!visible.length && (
              <tr><td colSpan={6} className="py-9 text-center text-muted">No attendance records for these filters.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}

function StatusBadge({ status }: { status: string }) {
  const style = status === "present"
    ? "bg-emerald-50 text-emerald-700"
    : status === "late"
      ? "bg-amber-50 text-amber-700"
      : "bg-rose-50 text-rose-700";
  return <span className={`rounded-full px-2.5 py-1 text-xs font-medium capitalize ${style}`}>{status}</span>;
}
