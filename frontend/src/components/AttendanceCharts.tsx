import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { AttendanceSummary } from "../api/client";
import Panel from "./Panel";

interface AttendanceChartsProps {
  summary: AttendanceSummary | null;
  period: "daily" | "monthly";
  onPeriodChange: (period: "daily" | "monthly") => void;
}

export default function AttendanceCharts({
  summary,
  period,
  onPeriodChange,
}: AttendanceChartsProps) {
  const data = Object.entries(summary?.counts ?? {})
    .sort(([left], [right]) => left.localeCompare(right))
    .map(([label, counts]) => ({
      label,
      present: counts.present ?? 0,
      late: counts.late ?? 0,
      absent: counts.absent ?? 0,
    }));
  return (
    <Panel
      title="Attendance trends"
      subtitle="Daily and monthly attendance by status"
      action={
        <select
          aria-label="Chart period"
          value={period}
          onChange={(event) => onPeriodChange(event.target.value as "daily" | "monthly")}
          className="rounded-lg border border-slate-200 px-3 py-2 text-sm text-ink"
        >
          <option value="daily">Daily</option>
          <option value="monthly">Monthly</option>
        </select>
      }
    >
      <div className="h-64">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 8, right: 12, left: -18, bottom: 0 }}>
            <CartesianGrid stroke="#edf1f7" vertical={false} />
            <XAxis dataKey="label" tickLine={false} axisLine={false} fontSize={11} />
            <YAxis allowDecimals={false} tickLine={false} axisLine={false} fontSize={11} />
            <Tooltip />
            <Line type="monotone" dataKey="present" stroke="#326bff" strokeWidth={3} dot={false} />
            <Line type="monotone" dataKey="late" stroke="#f59e0b" strokeWidth={2} dot={false} />
            <Line type="monotone" dataKey="absent" stroke="#ef5261" strokeWidth={2} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <div className="mt-2 flex gap-5 text-xs text-muted">
        <span><i className="mr-2 inline-block h-2 w-2 rounded-full bg-accent" />Present</span>
        <span><i className="mr-2 inline-block h-2 w-2 rounded-full bg-amber-500" />Late</span>
        <span><i className="mr-2 inline-block h-2 w-2 rounded-full bg-rose-500" />Absent</span>
      </div>
    </Panel>
  );
}
