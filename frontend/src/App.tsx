import { useState } from "react";
import { clearToken, getToken } from "./api/client";
import AppShell, { type PageKey } from "./components/AppShell";
import DashboardPage from "./pages/DashboardPage";
import LoginPage from "./pages/LoginPage";
import PeoplePage from "./pages/PeoplePage";
import PrivacyPage from "./pages/PrivacyPage";
import SessionsPage from "./pages/SessionsPage";

export default function App() {
  const [authenticated, setAuthenticated] = useState(Boolean(getToken()));
  const [page, setPage] = useState<PageKey>("dashboard");

  if (!authenticated) {
    return <LoginPage onSuccess={() => setAuthenticated(true)} />;
  }

  return (
    <AppShell
      page={page}
      onNavigate={setPage}
      onLogout={() => {
        clearToken();
        setAuthenticated(false);
      }}
    >
      {page === "dashboard" && <DashboardPage />}
      {page === "people" && <PeoplePage />}
      {page === "sessions" && <SessionsPage />}
      {page === "privacy" && <PrivacyPage />}
    </AppShell>
  );
}
