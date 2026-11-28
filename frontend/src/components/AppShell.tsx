import {
  Activity,
  BookOpenCheck,
  DoorOpen,
  LayoutDashboard,
  LockKeyhole,
  UsersRound,
} from "lucide-react";
import type { PropsWithChildren } from "react";

export type PageKey = "dashboard" | "people" | "sessions" | "privacy";

interface AppShellProps extends PropsWithChildren {
  page: PageKey;
  onNavigate: (page: PageKey) => void;
  onLogout: () => void;
}

const navigation: { key: PageKey; label: string; icon: typeof LayoutDashboard }[] = [
  { key: "dashboard", label: "Overview", icon: LayoutDashboard },
  { key: "people", label: "People", icon: UsersRound },
  { key: "sessions", label: "Sessions", icon: BookOpenCheck },
  { key: "privacy", label: "Privacy & audit", icon: LockKeyhole },
];

export default function AppShell({ page, onNavigate, onLogout, children }: AppShellProps) {
  return (
    <div className="min-h-screen bg-canvas text-ink">
      <aside className="fixed inset-y-0 left-0 z-10 hidden w-64 border-r border-slate-100 bg-white px-5 py-6 lg:block">
        <div className="flex items-center gap-3 px-2">
          <div className="grid h-10 w-10 place-items-center rounded-xl bg-accent text-white"><Activity size={21} /></div>
          <div><p className="font-bold tracking-tight">Attendwise</p><p className="text-xs text-muted">Smart attendance</p></div>
        </div>
        <nav className="mt-10 space-y-1">
          {navigation.map(({ key, label, icon: Icon }) => (
            <button key={key} onClick={() => onNavigate(key)} className={`flex w-full items-center gap-3 rounded-xl px-3 py-3 text-left text-sm transition ${page === key ? "bg-blue-50 font-semibold text-accent" : "text-muted hover:bg-slate-50 hover:text-ink"}`}>
              <Icon size={18} />{label}
            </button>
          ))}
        </nav>
        <div className="absolute bottom-6 left-5 right-5 rounded-2xl bg-slate-50 p-4">
          <p className="text-sm font-semibold">Privacy by default</p>
          <p className="mt-1 text-xs leading-5 text-muted">Only encrypted face embeddings are retained by default.</p>
        </div>
      </aside>
      <main className="lg:pl-64">
        <header className="sticky top-0 z-10 flex h-16 items-center justify-between border-b border-slate-100 bg-white/90 px-5 backdrop-blur md:px-8">
          <div className="flex items-center gap-2 lg:hidden">
            <Activity size={20} className="text-accent" />
            <span className="font-semibold">Attendwise</span>
          </div>
          <p className="hidden text-sm text-muted lg:block">Face recognition · Active liveness</p>
          <div className="ml-auto flex items-center gap-3">
            <span className="hidden text-xs text-muted sm:inline">Authorized workspace</span>
            <button className="button-secondary !px-3 !py-2" onClick={onLogout} aria-label="Sign out"><DoorOpen size={16} /><span className="hidden sm:inline">Sign out</span></button>
          </div>
        </header>
        <nav className="flex gap-2 overflow-x-auto border-b border-slate-100 bg-white px-4 py-2 lg:hidden">
          {navigation.map(({ key, label, icon: Icon }) => (
            <button key={key} onClick={() => onNavigate(key)} className={`flex shrink-0 items-center gap-2 rounded-lg px-3 py-2 text-sm ${page === key ? "bg-blue-50 font-medium text-accent" : "text-muted"}`}>
              <Icon size={16} />{label}
            </button>
          ))}
        </nav>
        {children}
      </main>
    </div>
  );
}
