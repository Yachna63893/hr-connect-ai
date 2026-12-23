import React, { useCallback, useState } from 'react';
import { AuthProvider, useAuth } from './lib/auth';
import { ThemeProvider } from './lib/theme';
import { Layout, type PageId } from './components/Layout';
import { PageLoader, Toast } from './components/UI';
import { LoginPage } from './pages/LoginPage';
import { DashboardPage } from './pages/DashboardPage';
import { EmployeesPage } from './pages/EmployeesPage';
import { MeetingAssistantPage } from './pages/MeetingAssistantPage';
import { DocumentsPage } from './pages/DocumentsPage';
import { FollowupsPage } from './pages/FollowupsPage';
import { MonthlyBriefingsPage } from './pages/MonthlyBriefingsPage';
import { StakeholderPortalPage } from './pages/StakeholderPortalPage';
import { ResolutionCenterPage } from './pages/ResolutionCenterPage';

const AppShell: React.FC = () => {
  const { user, loading } = useAuth();
  const [activePage, setActivePage] = useState<PageId>('dashboard');
  const [toast, setToast] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const notify = useCallback((type: 'success' | 'error', text: string) => {
    setToast({ type, text });
    window.setTimeout(() => {
      setToast((curr) => (curr?.text === text ? null : curr));
    }, 4200);
  }, []);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 dark:bg-navy-950">
        <PageLoader label="Initializing HR Connect AI..." />
      </div>
    );
  }

  if (!user) {
    return <LoginPage />;
  }

  return (
    <>
      <Layout activePage={activePage} onNavigate={setActivePage}>
        {activePage === 'dashboard' && <DashboardPage onNavigate={setActivePage} notify={notify} />}
        {activePage === 'employees' && <EmployeesPage notify={notify} />}
        {activePage === 'assistant' && <MeetingAssistantPage notify={notify} />}
        {activePage === 'briefings' && <MonthlyBriefingsPage notify={notify} />}
        {activePage === 'resolution' && <ResolutionCenterPage notify={notify} onNavigate={setActivePage} />}
        {activePage === 'documents' && <DocumentsPage notify={notify} />}
        {activePage === 'followups' && <FollowupsPage notify={notify} />}
      </Layout>
      <Toast message={toast} onDismiss={() => setToast(null)} />
    </>
  );
};

export default function App() {
  const briefingToken = new URLSearchParams(window.location.search).get('briefing_token');
  if (briefingToken) {
    return (
      <ThemeProvider>
        <StakeholderPortalPage token={briefingToken} />
      </ThemeProvider>
    );
  }
  return (
    <ThemeProvider>
      <AuthProvider>
        <AppShell />
      </AuthProvider>
    </ThemeProvider>
  );
}
