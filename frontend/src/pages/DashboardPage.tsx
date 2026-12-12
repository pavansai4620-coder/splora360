import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import {
  AlertTriangle,
  ArrowUpRight,
  Clock,
  FileText,
  FolderPlus,
  Globe,
  Play,
  RefreshCw,
  ShieldAlert,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { SiteTreeChart } from "@/components/charts/SiteTreeChart";
import { SploraOrbit } from "@/components/charts/SploraOrbit";
import { AnimatedNumber, BentoCard } from "@/components/ui/MotionPrimitives";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ProvenanceBadge,
  Skeleton,
} from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { toast } from "@/stores/toastStore";
import { useUIStore } from "@/stores/uiStore";

export function DashboardPage() {
  const activeProjectId = useUIStore((s) => s.activeProjectId);
  const navigate = useNavigate();
  const qc = useQueryClient();

  const { data: overview, isLoading } = useQuery({
    queryKey: ["project-overview", activeProjectId],
    queryFn: () => apiFetch<any>(`/projects/${activeProjectId}/overview`),
    enabled: !!activeProjectId,
    refetchInterval: (query) => {
      const status = query.state.data?.latest_crawl?.status;
      return status === "queued" || status === "running" ? 2000 : false;
    },
  });

  const latestCompletedId = overview?.latest_completed_crawl?.id;

  const { data: topIssues = [] } = useQuery({
    queryKey: ["crawl-issues-top", latestCompletedId],
    queryFn: () => apiFetch<any[]>(`/crawls/${latestCompletedId}/issues`),
    enabled: !!latestCompletedId,
  });

  const { data: crawlPages = [] } = useQuery({
    queryKey: ["crawl-pages-dash", latestCompletedId],
    queryFn: () => apiFetch<any[]>(`/crawls/${latestCompletedId}/pages`),
    enabled: !!latestCompletedId,
  });

  const { data: aeoGeo } = useQuery({
    queryKey: ["project-aeo-dash", activeProjectId, latestCompletedId],
    queryFn: () => apiFetch<any>(`/projects/${activeProjectId}/aeo-geo`),
    enabled: !!activeProjectId && !!latestCompletedId,
  });

  const startCrawlMutation = useMutation({
    mutationFn: () =>
      apiFetch(`/projects/${activeProjectId}/crawls`, {
        method: "POST",
        body: JSON.stringify({ engine: "httpx_bs4" }),
      }),
    onSuccess: () => {
      toast.success("Crawl started", "Running background site audit and 47 SEO rules.");
      qc.invalidateQueries({ queryKey: ["project-overview", activeProjectId] });
    },
    onError: (e: any) => toast.error("Failed to start crawl", e.message),
  });

  if (!activeProjectId) {
    return (
      <EmptyState
        icon={FolderPlus}
        title="Launch your first SEO intelligence project"
        description="Add a website domain to crawl live pages, evaluate 47 deterministic technical rules, and activate the Splora Orbit dashboard."
        action={<Button onClick={() => navigate("/projects")}>Create First Project</Button>}
      />
    );
  }

  if (isLoading) {
    return (
      <div className="space-y-5">
        <Skeleton className="h-24 w-full" />
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <Skeleton className="lg:col-span-7 h-80" />
          <Skeleton className="lg:col-span-5 h-80" />
        </div>
      </div>
    );
  }

  const latest = overview?.latest_crawl;
  const completed = overview?.latest_completed_crawl;
  const metrics = overview?.metrics || {};
  const isCrawling = latest?.status === "queued" || latest?.status === "running";
  const progressPct =
    latest && latest.pages_discovered > 0
      ? Math.min(100, Math.round((latest.pages_crawled / latest.pages_discovered) * 100))
      : 10;

  return (
    <div className="space-y-6">
      {/* Header Row */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="font-display text-2xl font-bold text-ink">{overview?.project?.name}</h1>
            <Badge variant="indigo">{overview?.project?.domain}</Badge>
            {overview?.project?.auto_crawl_frequency !== "none" && (
              <Badge variant="success">Auto: {overview?.project?.auto_crawl_frequency}</Badge>
            )}
          </div>
          <p className="text-xs text-muted mt-1">
            Real-time crawl intelligence · Measured metrics separated from unavailable third-party estimates
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <Button variant="secondary" onClick={() => navigate("/reports")}>
            Export Report
          </Button>
          <Button
            onClick={() => startCrawlMutation.mutate()}
            disabled={isCrawling || startCrawlMutation.isPending}
          >
            {isCrawling ? (
              <>
                <RefreshCw className="w-4 h-4 animate-spin" />
                Crawling ({latest.pages_crawled}/{latest.pages_discovered || "?"})
              </>
            ) : (
              <>
                <Play className="w-4 h-4" />
                Run Site Crawl
              </>
            )}
          </Button>
        </div>
      </div>

      {/* Active Crawl Banner */}
      {isCrawling && (
        <motion.div
          initial={{ opacity: 0, y: -6 }}
          animate={{ opacity: 1, y: 0 }}
        >
          <Card className="p-4 border-indigo/30 bg-lavender/45">
            <div className="flex items-center justify-between text-xs font-semibold text-ink mb-2">
              <span className="flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-indigo animate-ping" />
                Background crawl in progress ({latest.engine})...
              </span>
              <span className="font-mono tabular-nums">
                {latest.pages_crawled} crawled / {latest.pages_discovered} discovered
              </span>
            </div>
            <div className="w-full h-2 rounded-full bg-surface overflow-hidden">
              <motion.div
                className="h-full bg-gradient-to-r from-indigo to-violet"
                initial={{ width: 0 }}
                animate={{ width: `${progressPct}%` }}
                transition={{ duration: 0.35 }}
              />
            </div>
            {Array.isArray(latest.crawl_log_json) && latest.crawl_log_json.length > 0 && (
              <div className="mt-3 max-h-28 overflow-y-auto rounded-lg border border-border bg-surface p-2 font-mono text-[11px] space-y-1">
                {latest.crawl_log_json.slice(-6).reverse().map((log: any, idx: number) => (
                  <div key={idx} className="flex items-center justify-between gap-2 text-muted">
                    <span className="truncate text-ink">{log.url}</span>
                    <span className="shrink-0">
                      HTTP {log.status} · {log.ms ?? "—"}ms · {log.words}w
                    </span>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </motion.div>
      )}

      {/* Bento Row 1: Splora Orbit + Honest KPI Matrix */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <BentoCard delay={0.03} className="lg:col-span-7 p-6">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="font-display text-base font-bold text-ink">Splora Orbit</h2>
              <p className="text-xs text-muted">Interactive 5-pillar SEO health breakdown</p>
            </div>
            <ProvenanceBadge provenance={completed ? "estimated" : "unavailable"} />
          </div>

          <SploraOrbit
            overallScore={completed?.overall_score ?? null}
            pillars={{
              technical: completed?.technical_score ?? null,
              content: completed?.content_score ?? null,
              performance: completed?.performance_score ?? null,
              links: completed?.links_score ?? null,
              indexability: completed?.indexability_score ?? null,
            }}
            onSelectPillar={(pillar) => navigate(`/site-audit?category=${pillar}`)}
          />
        </BentoCard>

        {/* Measured vs Unavailable Bento Cards */}
        <div className="lg:col-span-5 grid grid-cols-2 gap-4">
          <BentoCard delay={0.06} className="p-4 flex flex-col justify-between">
            <div className="flex items-center justify-between">
              <FileText className="w-4 h-4 text-indigo" />
              <ProvenanceBadge provenance={metrics.pages_crawled?.provenance || "unavailable"} />
            </div>
            <div className="mt-4">
              <p className="text-xs text-muted">Pages Crawled</p>
              <p className="font-display font-bold text-2xl text-ink tabular-nums mt-0.5">
                <AnimatedNumber value={metrics.pages_crawled?.value} fallback="N/A" />
              </p>
            </div>
          </BentoCard>

          <BentoCard delay={0.1} className="p-4 flex flex-col justify-between">
            <div className="flex items-center justify-between">
              <Clock className="w-4 h-4 text-info" />
              <ProvenanceBadge provenance={metrics.avg_response_ms?.provenance || "unavailable"} />
            </div>
            <div className="mt-4">
              <p className="text-xs text-muted">Avg Response Time</p>
              <p className="font-display font-bold text-2xl text-ink tabular-nums mt-0.5">
                <AnimatedNumber value={metrics.avg_response_ms?.value} suffix=" ms" fallback="N/A" />
              </p>
            </div>
          </BentoCard>

          <BentoCard delay={0.14} className="p-4 flex flex-col justify-between">
            <div className="flex items-center justify-between">
              <ShieldAlert className="w-4 h-4 text-error" />
              <ProvenanceBadge provenance={completed ? "measured" : "unavailable"} />
            </div>
            <div className="mt-4">
              <p className="text-xs text-muted">Critical / Warnings</p>
              <p className="font-display font-bold text-2xl text-ink tabular-nums mt-0.5">
                {completed
                  ? `${overview.issue_counts.critical} / ${overview.issue_counts.warning}`
                  : "N/A"}
              </p>
            </div>
          </BentoCard>

          <BentoCard delay={0.18} className="p-4 flex flex-col justify-between">
            <div className="flex items-center justify-between">
              <Globe className="w-4 h-4 text-muted" />
              <ProvenanceBadge provenance={metrics.domain_authority?.provenance || "unavailable"} />
            </div>
            <div className="mt-4">
              <p className="text-xs text-muted">Global Domain Authority</p>
              <p className="font-display font-bold text-2xl text-muted tabular-nums mt-0.5">N/A</p>
              <p className="text-[10px] text-muted mt-0.5">Requires paid link index</p>
            </div>
          </BentoCard>
        </div>
      </div>

      {/* Bento Row 2: Score History & Top Audit Findings */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <BentoCard delay={0.2} className="lg:col-span-6 p-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="font-display text-sm font-bold text-ink">Score Evolution</h3>
              <p className="text-xs text-muted">Crawl-over-crawl Splora Score trajectory</p>
            </div>
            <Link to="/domain-overview" className="text-xs font-semibold text-indigo inline-flex items-center gap-1">
              Overview <ArrowUpRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          {overview?.score_history?.length > 0 ? (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={overview.score_history}>
                  <defs>
                    <linearGradient id="scoreFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#5146D8" stopOpacity={0.28} />
                      <stop offset="95%" stopColor="#5146D8" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" />
                  <XAxis
                    dataKey="crawl_id"
                    tickFormatter={(v) => `#${v}`}
                    tick={{ fontSize: 11, fill: "var(--text-secondary)" }}
                  />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "var(--text-secondary)" }} />
                  <Tooltip />
                  <Area
                    type="monotone"
                    dataKey="overall_score"
                    stroke="#5146D8"
                    strokeWidth={2.5}
                    fill="url(#scoreFill)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-56 flex items-center justify-center text-xs text-muted border border-dashed border-border rounded-xl">
              Run your first site crawl to chart historical scores.
            </div>
          )}
        </BentoCard>

        <BentoCard delay={0.24} className="lg:col-span-6 p-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="font-display text-sm font-bold text-ink">Priority Audit Findings</h3>
              <p className="text-xs text-muted">Highest-severity issues from latest crawl</p>
            </div>
            <Link to="/site-audit" className="text-xs font-semibold text-indigo inline-flex items-center gap-1">
              All 47 Rules <ArrowUpRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          {topIssues.length === 0 ? (
            <div className="h-56 flex items-center justify-center text-xs text-muted border border-dashed border-border rounded-xl">
              {completed ? "No audit issues found!" : "No completed crawl data yet."}
            </div>
          ) : (
            <div className="space-y-2.5 max-h-56 overflow-y-auto pr-1">
              {topIssues.slice(0, 6).map((iss) => (
                <div
                  key={iss.id}
                  onClick={() => navigate("/site-audit")}
                  className="p-3 rounded-xl border border-border bg-bg/60 hover:border-indigo/30 cursor-pointer transition flex items-start justify-between gap-3"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <Badge
                        variant={
                          iss.severity === "critical"
                            ? "error"
                            : iss.severity === "warning"
                            ? "warning"
                            : "info"
                        }
                      >
                        <AlertTriangle className="w-2.5 h-2.5" />
                        {iss.severity}
                      </Badge>
                      <span className="font-mono text-[11px] text-muted">{iss.rule_id}</span>
                    </div>
                    <p className="text-xs font-semibold text-ink mt-1 truncate">{iss.title}</p>
                    <p className="font-mono text-[11px] text-muted truncate">
                      {iss.affected_url || "Site-wide"}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </BentoCard>
      </div>

      {/* AEO · SEO · GEO · E-E-A-T Strip */}
      {aeoGeo?.has_crawl && (
        <BentoCard delay={0.22} className="p-5">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <div>
              <h3 className="font-display text-sm font-bold text-ink">AEO · SEO · GEO · E-E-A-T Readiness</h3>
              <p className="text-xs text-muted">Answer Engine & Generative AI Search citation readiness</p>
            </div>
            <Link to="/aeo-geo" className="text-xs font-semibold text-indigo inline-flex items-center gap-1">
              Full AEO/GEO Lab <ArrowUpRight className="w-3.5 h-3.5" />
            </Link>
          </div>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            {[
              { label: "SEO Score", val: aeoGeo.seo_score, color: "text-indigo" },
              { label: "AEO (Answer Engine)", val: aeoGeo.aeo_score, color: "text-violet" },
              { label: "GEO (Generative AI)", val: aeoGeo.geo_score, color: "text-info" },
              { label: "E-E-A-T Trust", val: aeoGeo.eeat_score, color: "text-success" },
            ].map((item) => (
              <div key={item.label} className="rounded-xl border border-border bg-surface-muted/40 p-3">
                <p className="text-[11px] text-muted">{item.label}</p>
                <p className={`font-display font-bold text-xl tabular-nums mt-0.5 ${item.color}`}>
                  <AnimatedNumber value={item.val} decimals={1} />
                  <span className="text-xs text-muted font-normal"> /100</span>
                </p>
              </div>
            ))}
          </div>
        </BentoCard>
      )}

      {/* Interactive D3 Site Architecture Tree */}
      {crawlPages.length > 0 && (
        <BentoCard delay={0.26} className="p-5">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <div>
              <h3 className="font-display text-sm font-bold text-ink">Site Architecture Tree</h3>
              <p className="text-xs text-muted">Interactive URL hierarchy colored by page SEO health (emerald &ge; 80, amber &ge; 60, red &lt; 60)</p>
            </div>
            <Link to="/on-page" className="text-xs font-semibold text-indigo inline-flex items-center gap-1">
              Inspect Pages <ArrowUpRight className="w-3.5 h-3.5" />
            </Link>
          </div>
          <SiteTreeChart pages={crawlPages} domain={overview?.project?.domain || "/"} />
        </BentoCard>
      )}
    </div>
  );
}
