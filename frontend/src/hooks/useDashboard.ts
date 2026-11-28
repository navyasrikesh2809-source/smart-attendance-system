import { useCallback, useEffect, useState } from "react";
import {
  apiRequest,
  type AttendanceRecord,
  type AttendanceSummary,
  type ClassSession,
  type Person,
} from "../api/client";

export interface DashboardData {
  people: Person[];
  sessions: ClassSession[];
  records: AttendanceRecord[];
  summary: AttendanceSummary | null;
  refresh: () => Promise<void>;
  error: string | null;
}

export function useDashboard(period: "daily" | "monthly" = "daily"): DashboardData {
  const [people, setPeople] = useState<Person[]>([]);
  const [sessions, setSessions] = useState<ClassSession[]>([]);
  const [records, setRecords] = useState<AttendanceRecord[]>([]);
  const [summary, setSummary] = useState<AttendanceSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const [nextPeople, nextSessions, nextRecords, nextSummary] = await Promise.all([
        apiRequest<Person[]>("/people"),
        apiRequest<ClassSession[]>("/sessions"),
        apiRequest<AttendanceRecord[]>("/attendance"),
        apiRequest<AttendanceSummary>(`/reports/summary?period=${period}`),
      ]);
      setPeople(nextPeople);
      setSessions(nextSessions);
      setRecords(nextRecords);
      setSummary(nextSummary);
      setError(null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load dashboard");
    }
  }, [period]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return { people, sessions, records, summary, refresh, error };
}
