import { useEffect } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  BarChart3,
  Bot,
  ChevronLeft,
  ChevronRight,
  FileDown,
  FileSearch,
  FolderKanban,
  Gauge,
  Globe,
  KeyRound,
  LayoutDashboard,
  Link2,
  LogOut,
  Moon,
  Search,
  Settings,
  ShieldCheck,
  Sun,
  Swords,
} from "lucide-react";

import { SploraLogo } from "@/components/brand/SploraLogo";
import { apiFetch } from "@/lib/api";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/stores/authStore";
import { useUIStore } from "@/stores/uiStore";

export interface ProjectSummary {
  id: number;
  name: string;
  domain: string;
  base_url: string;
  max_pages: number;
  max_depth: number;
  respect_robots: boolean;
  use_playwright: boolean;
}

const NAV_GROUPS = [
  {
    label: "Command",
    items: [
      { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
      { to: "/projects", label: "Projects", icon: FolderKanban },
      { to: "/domain-overview", label: "Domain Overview", icon: Globe },
    ],
  },
  {
    label: "Crawl & Audit",
    items: [
      { to: "/site-audit", label: "Site Audit (47 Rules)", icon: ShieldCheck },
      { to: "/on-page", label: "On-Page Inspector", icon: FileSearch },
      { to: "/performance", label: "Performance", icon: Gauge },
    ],
  },
  {
    label: "Intelligence",
    items: [
      { to: "/keywords", label: "Keywords", icon: KeyRound },
      { to: "/competitors", label: "Competitors", icon: Swords },
      { to: "/backlinks", label: "Link Profile", icon: Link2 },
      { to: "/search-console", label: "Search Console", icon: BarChart3 },
    ],
  },
  {
    label: "Workspace",
    items: [
      { to: "/ai-assistant", label: "AI Assistant", icon: Bot },
      { to: "/reports", label: "Reports & Exports", icon: FileDown },
      { to: "/settings", label: "Admin & Settings", icon: Settings },
    ],
  },
];

export function AppShell() {
  const navigate = useNavigate();
  const { user, logout } = useAuthStore();
  const { theme, toggleTheme, activeProjectId, setActiveProjectId, sidebarCollapsed, toggleSidebar } =
    useUIStore();

  const { data: projects = [] } = useQuery({
    queryKey: ["projects"],
    queryFn: () => apiFetch<ProjectSummary[]>("/projects"),
  });

  useEffect(() => {
    if (projects.length > 0 && (!activeProjectId || !projects.some((p) => p.id === activeProjectId))) {
      setActiveProjectId(projects[0].id);
    }
  }, [projects, activeProjectId, setActiveProjectId]);

  const activeProject = projects.find((p) => p.id === activeProjectId) || null;

  return (
    <div className="min-h-screen flex bg-bg text-ink">
      {/* Sidebar */}
      <aside
        className={cn(
          "sticky top-0 h-screen shrink-0 border-r border-border bg-surface flex flex-col transition-all duration-200 z-30",
          sidebarCollapsed ? "w-[72px]" : "w-[244px]"
        )}
      >
        <div className="h-14 px-4 flex items-center justify-between border-b border-border">
          <SploraLogo showText={!sidebarCollapsed} compact />
          <button
            type="button"
            onClick={toggleSidebar}
            className="p-1.5 rounded-lg text-muted hover:text-ink hover:bg-surface-muted"
            aria-label="Toggle sidebar"
          >
            {sidebarCollapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-2.5 py-3 space-y-4">
          {NAV_GROUPS.map((group) => (
            <div key={group.label}>
              {!sidebarCollapsed && (
                <p className="px-2.5 mb-1.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">
                  {group.label}
                </p>
              )}
              <div className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      className={({ isActive }) =>
                        cn(
                          "flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-[13px] font-medium transition-colors",
                          isActive
                            ? "bg-lavender text-indigo font-semibold"
                            : "text-muted hover:text-ink hover:bg-surface-muted"
                        )
                      }
                      title={item.label}
                    >
                      <Icon className="w-4 h-4 shrink-0" />
                      {!sidebarCollapsed && <span className="truncate">{item.label}</span>}
                    </NavLink>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="p-3 border-t border-border">
          <div className={cn("flex items-center gap-2.5", sidebarCollapsed && "justify-center")}>
            <div className="w-8 h-8 rounded-lg bg-indigo text-white font-display font-bold text-xs flex items-center justify-center shrink-0">
              {user?.full_name?.slice(0, 2).toUpperCase() || "SP"}
            </div>
            {!sidebarCollapsed && (
              <div className="min-w-0 flex-1">
                <p className="text-xs font-semibold text-ink truncate">{user?.full_name}</p>
                <p className="text-[11px] text-muted truncate">{user?.role}</p>
              </div>
            )}
            {!sidebarCollapsed && (
              <button
                type="button"
                onClick={() => {
                  logout();
                  navigate("/auth");
                }}
                className="p-1.5 rounded-lg text-muted hover:text-error hover:bg-error/10"
                title="Sign out"
              >
                <LogOut className="w-4 h-4" />
              </button>
            )}
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 h-14 bg-surface/90 backdrop-blur border-b border-border px-5 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <div className="flex items-center gap-2 bg-surface-muted border border-border rounded-lg px-2.5 py-1.5">
              <Search className="w-3.5 h-3.5 text-indigo shrink-0" />
              <select
                value={activeProjectId ?? ""}
                onChange={(e) => setActiveProjectId(e.target.value ? Number(e.target.value) : null)}
                className="bg-transparent text-xs font-semibold text-ink focus:outline-none pr-2 max-w-[240px]"
                aria-label="Active Website Project"
              >
                {projects.length === 0 ? (
                  <option value="">No projects yet</option>
                ) : (
                  projects.map((p) => (
                    <option key={p.id} value={p.id} className="bg-surface text-ink">
                      {p.name} ({p.domain})
                    </option>
                  ))
                )}
              </select>
            </div>
            {activeProject && (
              <span className="hidden md:inline-block font-mono text-[11px] text-muted truncate">
                {activeProject.base_url}
              </span>
            )}
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={toggleTheme}
              className="p-2 rounded-lg border border-border bg-surface text-muted hover:text-ink hover:bg-surface-muted transition"
              aria-label="Toggle Light/Dark Theme"
            >
              {theme === "dark" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
          </div>
        </header>

        <main className="flex-1 p-5 md:p-7 max-w-[1440px] w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
