export interface Person {
  id: string;
  external_id: string;
  full_name: string;
  group_name: string;
  consent_given: boolean;
  consent_at: string | null;
}

export interface ClassSession {
  id: string;
  course: string;
  group_name: string;
  starts_at: string;
  ends_at: string;
}

export interface AttendanceRecord {
  id: string;
  session_id: string;
  person_id: string;
  status: "present" | "late" | "absent";
  marked_at: string;
  confidence: number;
  liveness_passed: boolean;
}

export interface AttendanceSummary {
  period: string;
  counts: Record<string, Record<string, number>>;
  attendance_percent: Record<string, number>;
  low_attendance: { person_id: string; percentage: number }[];
}

const API_ROOT = import.meta.env.VITE_API_URL ?? "http://localhost:8000/api/v1";

export function getToken(): string | null {
  return sessionStorage.getItem("attendance_access_token");
}

export function saveToken(token: string): void {
  sessionStorage.setItem("attendance_access_token", token);
}

export function clearToken(): void {
  sessionStorage.removeItem("attendance_access_token");
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers);
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(`${API_ROOT}${path}`, { ...options, headers });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail ?? `Request failed (${response.status})`);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export async function downloadReport(format: "csv" | "xlsx"): Promise<void> {
  const token = getToken();
  const response = await fetch(`${API_ROOT}/attendance/export.${format}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!response.ok) throw new Error(`Export failed (${response.status})`);
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `attendance.${format}`;
  link.click();
  URL.revokeObjectURL(url);
}
