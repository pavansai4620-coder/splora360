import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarClock, FolderKanban, Play, Plus, Trash2, XCircle } from "lucide-react";

import { ProjectSummary } from "@/components/layout/AppShell";
import { BentoCard } from "@/components/ui/MotionPrimitives";
import {
  Badge,
  Button,
  Card,
  Dialog,
  DialogContent,
  DialogTrigger,
  EmptyState,
  ErrorBanner,
  Input,
} from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { toast } from "@/stores/toastStore";
import { useUIStore } from "@/stores/uiStore";

export function ProjectsPage() {
  const qc = useQueryClient();
  const { activeProjectId, setActiveProjectId } = useUIStore();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [maxPages, setMaxPages] = useState(30);
  const [maxDepth, setMaxDepth] = useState(3);
  const [schedule, setSchedule] = useState<"none" | "daily" | "weekly">("none");
  const [engine, setEngine] = useState<"httpx_bs4" | "scrapy" | "playwright">("httpx_bs4");
  const [error, setError] = useState<string | null>(null);

  const { data: projects = [], isLoading } = useQuery({
    queryKey: ["projects"],
    queryFn: () => apiFetch<ProjectSummary[]>("/projects"),
  });

  const { data: crawls = [] } = useQuery({
    queryKey: ["project-crawls", activeProjectId],
    queryFn: () => apiFetch<any[]>(`/projects/${activeProjectId}/crawls`),
    enabled: !!activeProjectId,
    refetchInterval: (q) =>
      q.state.data?.some((c: any) => c.status === "queued" || c.status === "running") ? 2000 : false,
  });

  const createProject = useMutation({
    mutationFn: () =>
      apiFetch<ProjectSummary>("/projects", {
        method: "POST",
        body: JSON.stringify({
          name,
          base_url: baseUrl,
          max_pages: Number(maxPages),
          max_depth: Number(maxDepth),
          respect_robots: true,
          auto_crawl_frequency: schedule,
        }),
      }),
    onSuccess: (created) => {
      setOpen(false);
      setName("");
      setBaseUrl("");
      setError(null);
      setActiveProjectId(created.id);
      toast.success("Project created", `${created.domain} is ready to crawl.`);
      qc.invalidateQueries({ queryKey: ["projects"] });
    },
    onError: (err: any) => setError(err.message),
  });

  const updateSchedule = useMutation({
    mutationFn: ({ id, freq }: { id: number; freq: string }) =>
      apiFetch(`/projects/${id}`, {
        method: "PUT",
        body: JSON.stringify({ auto_crawl_frequency: freq }),
      }),
    onSuccess: () => {
      toast.success("Schedule updated");
      qc.invalidateQueries({ queryKey: ["projects"] });
    },
  });

  const deleteProject = useMutation({
    mutationFn: (id: number) => apiFetch(`/projects/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      toast.info("Project deleted");
      qc.invalidateQueries({ queryKey: ["projects"] });
    },
  });

  const launchCrawl = useMutation({
    mutationFn: (pid: number) =>
      apiFetch(`/projects/${pid}/crawls`, {
        method: "POST",
        body: JSON.stringify({ engine }),
      }),
    onSuccess: () => {
      toast.success("Crawl started", `Engine: ${engine}`);
      qc.invalidateQueries({ queryKey: ["project-crawls", activeProjectId] });
      qc.invalidateQueries({ queryKey: ["project-overview", activeProjectId] });
    },
    onError: (err: any) => toast.error("Failed to start crawl", err.message),
  });

  const cancelCrawl = useMutation({
    mutationFn: (jobId: number) => apiFetch(`/crawls/${jobId}/cancel`, { method: "POST" }),
    onSuccess: () => {
      toast.info("Crawl cancelled");
      qc.invalidateQueries({ queryKey: ["project-crawls", activeProjectId] });
    },
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-ink">Website Projects & Crawls</h1>
          <p className="text-xs text-muted mt-1">
            Manage domains, SSRF-validated crawl limits, recurring schedules, and crawler engines.
          </p>
        </div>

        <Dialog open={open} onOpenChange={setOpen}>
          <DialogTrigger asChild>
            <Button>
              <Plus className="w-4 h-4" /> New Project
            </Button>
          </DialogTrigger>
          <DialogContent
            title="Create Website Project"
            description="Target URLs are validated against SSRF and private network policies."
          >
            {error && <div className="mb-3"><ErrorBanner message={error} /></div>}
            <div className="space-y-3">
              <div>
                <label className="block text-xs font-semibold mb-1">Project Name</label>
                <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Acme Marketing Site" />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Target Website URL</label>
                <Input value={baseUrl} onChange={(e) => setBaseUrl(e.target.value)} placeholder="https://example.com" />
              </div>
              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">Max Pages</label>
                  <Input type="number" value={maxPages} onChange={(e) => setMaxPages(Number(e.target.value))} />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Max Depth</label>
                  <Input type="number" value={maxDepth} onChange={(e) => setMaxDepth(Number(e.target.value))} />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Schedule</label>
                  <select
                    value={schedule}
                    onChange={(e) => setSchedule(e.target.value as any)}
                    className="w-full h-9 px-2 rounded-lg border border-border bg-surface text-xs"
                  >
                    <option value="none">Manual</option>
                    <option value="daily">Daily</option>
                    <option value="weekly">Weekly</option>
                  </select>
                </div>
              </div>
              <Button
                className="w-full mt-2"
                onClick={() => createProject.mutate()}
                disabled={createProject.isPending}
              >
                {createProject.isPending ? "Validating DNS & Creating..." : "Create Project"}
              </Button>
            </div>
          </DialogContent>
        </Dialog>
      </div>

      {error && !open && <ErrorBanner message={error} />}

      {!isLoading && projects.length === 0 ? (
        <EmptyState
          icon={FolderKanban}
          title="No website projects configured"
          description="Create a project with any public https:// domain to begin crawling and auditing."
          action={<Button onClick={() => setOpen(true)}>Add Website</Button>}
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {projects.map((p, idx) => {
            const isSelected = p.id === activeProjectId;
            return (
              <BentoCard
                key={p.id}
                delay={idx * 0.04}
                className={`p-5 flex flex-col justify-between ${
                  isSelected ? "ring-2 ring-indigo/40 border-indigo/40" : ""
                }`}
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h3 className="font-display font-bold text-base text-ink">{p.name}</h3>
                      <p className="font-mono text-xs text-indigo mt-0.5">{p.domain}</p>
                    </div>
                    <button
                      type="button"
                      onClick={() => deleteProject.mutate(p.id)}
                      className="p-1.5 rounded-lg text-muted hover:text-error hover:bg-error/10"
                      title="Delete project"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                  <div className="flex flex-wrap gap-1.5 mt-3">
                    <Badge>{p.max_pages} max pages</Badge>
                    <Badge>Depth {p.max_depth}</Badge>
                    <Badge variant="indigo">{p.respect_robots ? "robots.txt obeyed" : "ignore robots"}</Badge>
                  </div>
                  <div className="mt-3 flex items-center gap-2 text-xs">
                    <CalendarClock className="w-3.5 h-3.5 text-muted" />
                    <span className="text-muted">Auto-crawl:</span>
                    <select
                      value={p.auto_crawl_frequency || "none"}
                      onChange={(e) => updateSchedule.mutate({ id: p.id, freq: e.target.value })}
                      className="h-7 px-2 rounded border border-border bg-surface-muted text-[11px] font-medium text-ink"
                    >
                      <option value="none">Manual only</option>
                      <option value="daily">Daily</option>
                      <option value="weekly">Weekly</option>
                    </select>
                  </div>
                </div>

                <div className="flex items-center gap-2 mt-5 pt-4 border-t border-border">
                  <Button
                    variant={isSelected ? "lavender" : "secondary"}
                    size="sm"
                    className="flex-1"
                    onClick={() => setActiveProjectId(p.id)}
                  >
                    {isSelected ? "Active Project" : "Select"}
                  </Button>
                  <Button
                    size="sm"
                    onClick={() => {
                      setActiveProjectId(p.id);
                      launchCrawl.mutate(p.id);
                    }}
                    disabled={launchCrawl.isPending}
                  >
                    <Play className="w-3.5 h-3.5" /> Crawl
                  </Button>
                </div>
              </BentoCard>
            );
          })}
        </div>
      )}

      {activeProjectId && (
        <Card className="p-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
            <div>
              <h2 className="font-display font-bold text-base text-ink">Crawl Job History</h2>
              <p className="text-xs text-muted">Persistent background crawl queue for the active project</p>
            </div>
            <div className="flex items-center gap-2">
              <select
                value={engine}
                onChange={(e) => setEngine(e.target.value as any)}
                className="h-9 px-3 rounded-lg border border-border bg-surface text-xs font-medium text-ink"
              >
                <option value="httpx_bs4">HTTPX + BeautifulSoup (Fast)</option>
                <option value="scrapy">Scrapy Spider Engine</option>
                <option value="playwright">Playwright Chromium (JS SPA)</option>
              </select>
              <Button size="sm" onClick={() => launchCrawl.mutate(activeProjectId)}>
                <Play className="w-3.5 h-3.5" /> Start Crawl
              </Button>
            </div>
          </div>

          {crawls.length === 0 ? (
            <p className="text-xs text-muted py-6 text-center">No crawls executed yet for this project.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-border text-muted">
                    <th className="py-2.5 px-3">Job</th>
                    <th className="py-2.5 px-3">Engine</th>
                    <th className="py-2.5 px-3">Status</th>
                    <th className="py-2.5 px-3">Pages</th>
                    <th className="py-2.5 px-3">Overall Score</th>
                    <th className="py-2.5 px-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {crawls.map((c) => (
                    <tr key={c.id} className="border-b border-border/60 last:border-0">
                      <td className="py-2.5 px-3 font-mono">#{c.id}</td>
                      <td className="py-2.5 px-3 font-mono">{c.engine}</td>
                      <td className="py-2.5 px-3">
                        <Badge
                          variant={
                            c.status === "completed"
                              ? "success"
                              : c.status === "failed"
                              ? "error"
                              : c.status === "running" || c.status === "queued"
                              ? "indigo"
                              : "neutral"
                          }
                        >
                          {c.status}
                        </Badge>
                        {c.error_message && (
                          <p className="text-[11px] text-error mt-1 max-w-xs truncate">{c.error_message}</p>
                        )}
                      </td>
                      <td className="py-2.5 px-3 font-mono tabular-nums">
                        {c.pages_crawled} / {c.pages_discovered}
                      </td>
                      <td className="py-2.5 px-3 font-mono font-semibold tabular-nums">
                        {c.overall_score !== null ? `${c.overall_score}/100` : "—"}
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        {(c.status === "queued" || c.status === "running") && (
                          <Button variant="ghost" size="sm" onClick={() => cancelCrawl.mutate(c.id)}>
                            <XCircle className="w-3.5 h-3.5 text-error" /> Cancel
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
