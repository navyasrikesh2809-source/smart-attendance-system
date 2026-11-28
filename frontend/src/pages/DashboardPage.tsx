import { AlertTriangle, ArrowDownToLine, CalendarDays, Fingerprint, UsersRound } from "lucide-react";
import { useState } from "react";
import { downloadReport } from "../api/client";
import type { ReactNode } from "react";
import AttendanceCharts from "../components/AttendanceCharts";
import AttendanceTable from "../components/AttendanceTable";
import Panel from "../components/Panel";
import RecognitionPanel from "../components/RecognitionPanel";
import { useDashboard } from "../hooks/useDashboard";

export default function DashboardPage() {
  const [period, setPeriod] = useState<"daily" | "monthly">("daily");
  const [exportError, setExportError] = useState("");
  const dashboard = useDashboard(period);
  const presentToday = dashboard.records.filter((row) => row.status === "present").length;
  const lowAttendance = dashboard.summary?.low_attendance ?? [];
  const peopleById = new Map(dashboard.people.map((person) => [person.id, person]));
  const showDownloadError = (reason: unknown) => {
    setExportError(reason instanceof Error ? reason.message : "Report export failed.");
  };

  return (
    <div className="mx-auto max-w-[1500px] space-y-6 p-5 md:p-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-medium text-accent">Attendance overview</p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight md:text-3xl">Good day, team</h1>
          <p className="mt-2 text-sm text-muted">Monitor sessions and review recent check-ins.</p>
        </div>
        <div className="flex gap-2">
          <button className="button-secondary" onClick={() => void downloadReport("csv").catch(showDownloadError)}><ArrowDownToLine size={16} />CSV</button>
          <button className="button-secondary" onClick={() => void downloadReport("xlsx").catch(showDownloadError)}><ArrowDownToLine size={16} />Excel</button>
        </div>
      </div>
      {dashboard.error && <div role="alert" className="rounded-xl border border-rose-100 bg-rose-50 p-4 text-sm text-rose-700">{dashboard.error}</div>}
      {exportError && <div role="alert" className="rounded-xl border border-rose-100 bg-rose-50 p-4 text-sm text-rose-700">{exportError}</div>}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard label="Registered people" value={dashboard.people.length} icon={<UsersRound size={19} />} tone="blue" />
        <MetricCard label="Scheduled sessions" value={dashboard.sessions.length} icon={<CalendarDays size={19} />} tone="violet" />
        <MetricCard label="Present records" value={presentToday} icon={<Fingerprint size={19} />} tone="green" />
        <MetricCard label="Low attendance alerts" value={lowAttendance.length} icon={<AlertTriangle size={19} />} tone="amber" />
      </div>
      <RecognitionPanel sessions={dashboard.sessions} />
      <div className="grid gap-6 xl:grid-cols-[1.3fr_0.7fr]">
        <AttendanceCharts summary={dashboard.summary} period={period} onPeriodChange={setPeriod} />
        <Panel title="Low attendance" subtitle="People below the 75% alert threshold">
          <div className="space-y-3">
            {lowAttendance.map((alert) => (
              <div key={alert.person_id} className="flex items-center justify-between rounded-xl bg-amber-50/70 px-4 py-3">
                <div><p className="text-sm font-medium">{peopleById.get(alert.person_id)?.full_name ?? "Person"}</p><p className="text-xs text-muted">{peopleById.get(alert.person_id)?.group_name ?? "—"}</p></div>
                <span className="rounded-full bg-white px-2.5 py-1 text-xs font-semibold text-amber-700">{alert.percentage}%</span>
              </div>
            ))}
            {!lowAttendance.length && <p className="py-8 text-center text-sm text-muted">No low attendance alerts.</p>}
          </div>
        </Panel>
      </div>
      <AttendanceTable records={dashboard.records} people={dashboard.people} sessions={dashboard.sessions} />
    </div>
  );
}

function MetricCard({
  label,
  value,
  icon,
  tone,
}: {
  label: string;
  value: number;
  icon: ReactNode;
  tone: "blue" | "violet" | "green" | "amber";
}) {
  const styles = {
    blue: "bg-blue-50 text-blue-700",
    violet: "bg-violet-50 text-violet-700",
    green: "bg-emerald-50 text-emerald-700",
    amber: "bg-amber-50 text-amber-700",
  };
  return (
    <div className="rounded-2xl border border-slate-100 bg-white p-5 shadow-card">
      <div className="flex items-center justify-between"><span className="text-sm text-muted">{label}</span><span className={`grid h-9 w-9 place-items-center rounded-xl ${styles[tone]}`}>{icon}</span></div>
      <p className="mt-5 text-3xl font-semibold tracking-tight">{value}</p>
      <p className="mt-1 text-xs text-muted">Current records</p>
    </div>
  );
}
