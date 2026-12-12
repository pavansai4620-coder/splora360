import { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import { AppShell } from "@/components/layout/AppShell";
import { ToastViewport } from "@/components/ui/MotionPrimitives";
import { Skeleton } from "@/components/ui/primitives";
import { useAuthStore } from "@/stores/authStore";

const AuthPage = lazy(() => import("@/pages/AuthPage").then((m) => ({ default: m.AuthPage })));
const DashboardPage = lazy(() => import("@/pages/DashboardPage").then((m) => ({ default: m.DashboardPage })));
const ProjectsPage = lazy(() => import("@/pages/ProjectsPage").then((m) => ({ default: m.ProjectsPage })));
const DomainOverviewPage = lazy(() => import("@/pages/DomainOverviewPage").then((m) => ({ default: m.DomainOverviewPage })));
const SiteAuditPage = lazy(() => import("@/pages/SiteAuditPage").then((m) => ({ default: m.SiteAuditPage })));
const OnPageInspectorPage = lazy(() => import("@/pages/OnPageInspectorPage").then((m) => ({ default: m.OnPageInspectorPage })));
const PerformancePage = lazy(() => import("@/pages/PerformancePage").then((m) => ({ default: m.PerformancePage })));
const KeywordsPage = lazy(() => import("@/pages/KeywordsPage").then((m) => ({ default: m.KeywordsPage })));
const CompetitorsPage = lazy(() => import("@/pages/CompetitorsPage").then((m) => ({ default: m.CompetitorsPage })));
const BacklinksPage = lazy(() => import("@/pages/BacklinksPage").then((m) => ({ default: m.BacklinksPage })));
const SearchConsolePage = lazy(() => import("@/pages/SearchConsolePage").then((m) => ({ default: m.SearchConsolePage })));
const AiAssistantPage = lazy(() => import("@/pages/AiAssistantPage").then((m) => ({ default: m.AiAssistantPage })));
const ReportsPage = lazy(() => import("@/pages/ReportsPage").then((m) => ({ default: m.ReportsPage })));
const AdminSettingsPage = lazy(() => import("@/pages/AdminSettingsPage").then((m) => ({ default: m.AdminSettingsPage })));
const AeoGeoPage = lazy(() => import("@/pages/AeoGeoPage").then((m) => ({ default: m.AeoGeoPage })));
const DeepDiagnosticsPage = lazy(() => import("@/pages/DeepDiagnosticsPage").then((m) => ({ default: m.DeepDiagnosticsPage })));
const ShareReportPage = lazy(() => import("@/pages/ShareReportPage").then((m) => ({ default: m.ShareReportPage })));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      retry: 1,
    },
  },
});

function PageLoader() {
  return (
    <div className="space-y-4 p-2">
      <Skeleton className="h-10 w-64" />
      <Skeleton className="h-64 w-full" />
    </div>
  );
}

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const token = useAuthStore((s) => s.token);
  if (!token) {
    return <Navigate to="/auth" replace />;
  }
  return <>{children}</>;
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Suspense fallback={<PageLoader />}>
          <Routes>
            <Route path="/auth" element={<AuthPage />} />
            <Route path="/share/:token" element={<ShareReportPage />} />
            <Route
              path="/"
              element={
                <ProtectedRoute>
                  <AppShell />
                </ProtectedRoute>
              }
            >
              <Route index element={<Navigate to="/dashboard" replace />} />
              <Route path="dashboard" element={<DashboardPage />} />
              <Route path="projects" element={<ProjectsPage />} />
              <Route path="domain-overview" element={<DomainOverviewPage />} />
              <Route path="site-audit" element={<SiteAuditPage />} />
              <Route path="on-page" element={<OnPageInspectorPage />} />
              <Route path="performance" element={<PerformancePage />} />
              <Route path="keywords" element={<KeywordsPage />} />
              <Route path="competitors" element={<CompetitorsPage />} />
              <Route path="backlinks" element={<BacklinksPage />} />
              <Route path="search-console" element={<SearchConsolePage />} />
              <Route path="aeo-geo" element={<AeoGeoPage />} />
              <Route path="diagnostics" element={<DeepDiagnosticsPage />} />
              <Route path="ai-assistant" element={<AiAssistantPage />} />
              <Route path="reports" element={<ReportsPage />} />
              <Route path="settings" element={<AdminSettingsPage />} />
            </Route>
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        </Suspense>
        <ToastViewport />
      </BrowserRouter>
    </QueryClientProvider>
  );
}
