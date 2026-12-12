import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import {
  BarChart3,
  Bot,
  FileDown,
  FileSearch,
  FolderKanban,
  Gauge,
  Globe,
  KeyRound,
  LayoutDashboard,
  Link2,
  Moon,
  Search,
  Settings,
  ShieldCheck,
  Sparkles,
  Sun,
  Swords,
  Terminal,
} from "lucide-react";

import { useUIStore } from "@/stores/uiStore";
import { ProjectSummary } from "@/components/layout/AppShell";

const ROUTE_COMMANDS = [
  { label: "Dashboard & Splora Orbit", path: "/dashboard", icon: LayoutDashboard, group: "Navigation" },
  { label: "Website Projects & Crawls", path: "/projects", icon: FolderKanban, group: "Navigation" },
  { label: "Domain Overview, Sitemap & Robots Tester", path: "/domain-overview", icon: Globe, group: "Navigation" },
  { label: "Site Audit (47 Rules) & Crawl Diff", path: "/site-audit", icon: ShieldCheck, group: "Navigation" },
  { label: "On-Page Inspector & SERP Simulator", path: "/on-page", icon: FileSearch, group: "Navigation" },
  { label: "Website Performance & Core Web Vitals", path: "/performance", icon: Gauge, group: "Navigation" },
  { label: "Deep Technical, JS Diff & CI/CD Suite", path: "/diagnostics", icon: Terminal, group: "Navigation" },
  { label: "AEO · SEO · GEO Score & llms.txt", path: "/aeo-geo", icon: Sparkles, group: "Navigation" },
  { label: "Keywords & Cannibalization Detector", path: "/keywords", icon: KeyRound, group: "Navigation" },
  { label: "Competitor Website Comparison", path: "/competitors", icon: Swords, group: "Navigation" },
  { label: "Link Profile & Internal Equity Graph", path: "/backlinks", icon: Link2, group: "Navigation" },
  { label: "Google Search Console", path: "/search-console", icon: BarChart3, group: "Navigation" },
  { label: "AI SEO Assistant", path: "/ai-assistant", icon: Bot, group: "Navigation" },
  { label: "Reports & Exports (PDF / XLSX / CSV)", path: "/reports", icon: FileDown, group: "Navigation" },
  { label: "Admin & Integration Settings", path: "/settings", icon: Settings, group: "Navigation" },
];

export function CommandPalette({
  open,
  onClose,
  projects,
}: {
  open: boolean;
  onClose: () => void;
  projects: ProjectSummary[];
}) {
  const navigate = useNavigate();
  const { theme, toggleTheme, setActiveProjectId } = useUIStore();
  const [query, setQuery] = useState("");
  const [activeIdx, setActiveIdx] = useState(0);

  const items = useMemo(() => {
    const q = query.toLowerCase().trim();
    const list = [
      ...ROUTE_COMMANDS.map((r) => ({
        id: `route-${r.path}`,
        label: r.label,
        hint: r.group,
        icon: r.icon,
        action: () => navigate(r.path),
      })),
      ...projects.map((p) => ({
        id: `proj-${p.id}`,
        label: `Switch Project: ${p.name} (${p.domain})`,
        hint: "Project",
        icon: Globe,
        action: () => {
          setActiveProjectId(p.id);
          navigate("/dashboard");
        },
      })),
      {
        id: "action-theme",
        label: theme === "dark" ? "Switch to Light Mode" : "Switch to Dark Mode",
        hint: "Action",
        icon: theme === "dark" ? Sun : Moon,
        action: () => toggleTheme(),
      },
    ];
    if (!q) return list;
    return list.filter(
      (i) => i.label.toLowerCase().includes(q) || i.hint.toLowerCase().includes(q)
    );
  }, [query, projects, theme, navigate, setActiveProjectId, toggleTheme]);

  useEffect(() => {
    setActiveIdx(0);
  }, [query, open]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      else if (e.key === "ArrowDown") {
        e.preventDefault();
        setActiveIdx((i) => Math.min(items.length - 1, i + 1));
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        setActiveIdx((i) => Math.max(0, i - 1));
      } else if (e.key === "Enter" && items[activeIdx]) {
        e.preventDefault();
        items[activeIdx].action();
        onClose();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, items, activeIdx, onClose]);

  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50 flex items-start justify-center pt-[14vh] px-4">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 bg-ink/40 backdrop-blur-[2px]"
          />
          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: -8 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: -8 }}
            transition={{ duration: 0.16 }}
            className="relative z-10 w-full max-w-lg rounded-2xl border border-border bg-surface shadow-elevated overflow-hidden"
          >
            <div className="flex items-center gap-3 px-4 py-3 border-b border-border">
              <Search className="w-4 h-4 text-indigo shrink-0" />
              <input
                autoFocus
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Jump to page, switch project, or toggle theme..."
                className="w-full bg-transparent text-sm text-ink placeholder:text-muted focus:outline-none"
              />
              <kbd className="px-1.5 py-0.5 text-[10px] font-mono rounded bg-surface-muted border border-border text-muted">
                ESC
              </kbd>
            </div>
            <div className="max-h-80 overflow-y-auto p-2 space-y-0.5">
              {items.length === 0 ? (
                <p className="text-xs text-muted text-center py-6">No matching commands.</p>
              ) : (
                items.map((item, idx) => {
                  const Icon = item.icon;
                  const active = idx === activeIdx;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onMouseEnter={() => setActiveIdx(idx)}
                      onClick={() => {
                        item.action();
                        onClose();
                      }}
                      className={`w-full flex items-center justify-between px-3 py-2.5 rounded-xl text-left text-xs transition ${
                        active ? "bg-lavender text-indigo font-semibold" : "text-ink hover:bg-surface-muted"
                      }`}
                    >
                      <span className="flex items-center gap-2.5 min-w-0">
                        <Icon className="w-4 h-4 shrink-0" />
                        <span className="truncate">{item.label}</span>
                      </span>
                      <span className="text-[10px] font-mono text-muted shrink-0 ml-2">
                        {item.hint}
                      </span>
                    </button>
                  );
                })
              )}
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}
