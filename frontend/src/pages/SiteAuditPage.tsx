import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import { CheckCircle2, GitCompare, ShieldCheck, Sparkles } from "lucide-react";

import { MarkdownRenderer } from "@/components/ui/MarkdownRenderer";
import { SlideOverDrawer } from "@/components/ui/MotionPrimitives";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { useUIStore } from "@/stores/uiStore";

export function SiteAuditPage() {
  const activeProjectId = useUIStore((s) => s.activeProjectId);
  const [searchParams] = useSearchParams();
  const [category, setCategory] = useState<string>(searchParams.get("category") || "all");
  const [severity, setSeverity] = useState<string>("all");
  const [selectedIssue, setSelectedIssue] = useState<any | null>(null);
  const [aiFixText, setAiFixText] = useState<string | null>(null);
  const [baseCrawlId, setBaseCrawlId] = useState<string>("");
  const [targetCrawlId, setTargetCrawlId] = useState<string>("");

  const { data: overview } = useQuery({
    queryKey: ["project-overview", activeProjectId],
    queryFn: () => apiFetch<any>(`/projects/${activeProjectId}/overview`),
    enabled: !!activeProjectId,
  });

  const jobId = overview?.latest_completed_crawl?.id;

  const { data: issues = [] } = useQuery({
    queryKey: ["crawl-issues", jobId, category, severity],
    queryFn: () => {
      const params = new URLSearchParams();
      if (category !== "all") params.set("category", category);
      if (severity !== "all") params.set("severity", severity);
      return apiFetch<any[]>(`/crawls/${jobId}/issues?${params.toString()}`);
    },
    enabled: !!jobId,
  });

  const { data: rules = [] } = useQuery({
    queryKey: ["crawl-rules", jobId],
    queryFn: () => apiFetch<any[]>(`/crawls/${jobId}/rules`),
    enabled: !!jobId,
  });

  const { data: diff } = useQuery({
    queryKey: ["crawl-diff", activeProjectId, baseCrawlId, targetCrawlId],
    queryFn: () => {
      const p = new URLSearchParams();
      if (baseCrawlId) p.set("base_crawl_id", baseCrawlId);
      if (targetCrawlId) p.set("target_crawl_id", targetCrawlId);
      return apiFetch<any>(`/projects/${activeProjectId}/crawl-diff?${p.toString()}`);
    },
    enabled: !!activeProjectId,
  });

  const fixWithAi = useMutation({
    mutationFn: (issueId: number) =>
      apiFetch<any>(`/projects/${activeProjectId}/issues/${issueId}/ai-fix`, {
        method: "POST",
      }),
    onSuccess: (res) => {
      setAiFixText(res.response || res.error || "No guidance returned.");
    },
  });

  const openIssueDrawer = (iss: any, triggerAi = false) => {
    setSelectedIssue(iss);
    setAiFixText(null);
    if (triggerAi) {
      fixWithAi.mutate(iss.id);
    }
  };

  if (!jobId) {
    return (
      <EmptyState
        icon={ShieldCheck}
        title="No audit results yet"
        description="Complete a site crawl to evaluate all 47 deterministic technical and on-page SEO validation rules."
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-ink">Technical SEO Site Audit</h1>
          <p className="text-xs text-muted mt-1">
            47 deterministic validation rules, Crawl-over-Crawl Diff, and one-click AI Remediation
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="h-9 px-3 rounded-lg border border-border bg-surface text-xs font-medium text-ink"
          >
            <option value="all">All Pillars</option>
            <option value="technical">Technical & Security</option>
            <option value="content">Content & On-Page</option>
            <option value="performance">Performance</option>
            <option value="links">Links & Schema</option>
            <option value="indexability">Indexability</option>
          </select>

          <select
            value={severity}
            onChange={(e) => setSeverity(e.target.value)}
            className="h-9 px-3 rounded-lg border border-border bg-surface text-xs font-medium text-ink"
          >
            <option value="all">All Severities</option>
            <option value="critical">Critical</option>
            <option value="warning">Warning</option>
            <option value="info">Info</option>
          </select>
        </div>
      </div>

      <Tabs defaultValue="issues">
        <TabsList>
          <TabsTrigger value="issues">Detected Issues ({issues.length})</TabsTrigger>
          <TabsTrigger value="rules">All 47 Rules Matrix ({rules.length})</TabsTrigger>
          <TabsTrigger value="diff">
            <GitCompare className="w-3.5 h-3.5 inline mr-1" /> Crawl Diff
          </TabsTrigger>
        </TabsList>

        <TabsContent value="issues" className="mt-4">
          {issues.length === 0 ? (
            <Card className="p-8 text-center text-sm text-muted">
              No issues match the selected filters.
            </Card>
          ) : (
            <div className="space-y-3">
              {issues.map((iss) => (
                <Card
                  key={iss.id}
                  className="p-4 hover:border-indigo/35 transition cursor-pointer"
                  onClick={() => openIssueDrawer(iss)}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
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
                        {iss.severity}
                      </Badge>
                      <Badge variant="indigo">{iss.category}</Badge>
                      <span className="font-mono text-xs text-muted">{iss.rule_id}</span>
                      <h3 className="font-display font-semibold text-sm text-ink">{iss.title}</h3>
                    </div>
                    <div className="flex items-center gap-2">
                      {iss.evidence && (
                        <span className="font-mono text-[11px] px-2 py-0.5 rounded bg-surface-muted text-muted">
                          {iss.evidence}
                        </span>
                      )}
                      <Button
                        size="sm"
                        variant="lavender"
                        onClick={(e) => {
                          e.stopPropagation();
                          openIssueDrawer(iss, true);
                        }}
                      >
                        <Sparkles className="w-3 h-3" /> Fix with AI
                      </Button>
                    </div>
                  </div>
                  <p className="font-mono text-xs text-indigo mt-1.5 break-all">
                    {iss.affected_url || "Site-wide"}
                  </p>
                  <p className="text-xs text-muted mt-1.5">{iss.description}</p>
                </Card>
              ))}
            </div>
          )}
        </TabsContent>

        <TabsContent value="rules" className="mt-4">
          <Card className="overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-border bg-surface-muted/60 text-muted">
                    <th className="py-2.5 px-4">Rule ID</th>
                    <th className="py-2.5 px-4">Pillar</th>
                    <th className="py-2.5 px-4">Severity</th>
                    <th className="py-2.5 px-4">Validation Check</th>
                    <th className="py-2.5 px-4">Status</th>
                    <th className="py-2.5 px-4 text-right">Failures</th>
                  </tr>
                </thead>
                <tbody>
                  {rules.map((r) => (
                    <tr key={r.rule_id} className="border-b border-border/60 last:border-0">
                      <td className="py-2.5 px-4 font-mono font-semibold">{r.rule_id}</td>
                      <td className="py-2.5 px-4 capitalize">{r.category}</td>
                      <td className="py-2.5 px-4">
                        <Badge
                          variant={
                            r.severity === "critical"
                              ? "error"
                              : r.severity === "warning"
                              ? "warning"
                              : "info"
                          }
                        >
                          {r.severity}
                        </Badge>
                      </td>
                      <td className="py-2.5 px-4 font-medium text-ink">{r.title}</td>
                      <td className="py-2.5 px-4">
                        {r.passed ? (
                          <span className="inline-flex items-center gap-1 text-success font-semibold">
                            <CheckCircle2 className="w-3.5 h-3.5" /> Passed
                          </span>
                        ) : (
                          <span className="text-error font-semibold">Failed</span>
                        )}
                      </td>
                      <td className="py-2.5 px-4 text-right font-mono tabular-nums">{r.failed_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </TabsContent>

        <TabsContent value="diff" className="mt-4 space-y-4">
          {!diff?.has_comparison ? (
            <Card className="p-8 text-center text-xs text-muted">
              {diff?.message || "Run at least 2 completed crawls to compare improvements and regressions."}
            </Card>
          ) : (
            <>
              <Card className="p-5 flex flex-wrap items-center justify-between gap-4">
                <div className="flex flex-wrap items-center gap-3 text-xs">
                  <span>Base:</span>
                  <select
                    value={baseCrawlId || diff.base_crawl.id}
                    onChange={(e) => setBaseCrawlId(e.target.value)}
                    className="h-8 px-2.5 rounded-lg border border-border bg-surface font-mono"
                  >
                    {diff.available_crawls.map((c: any) => (
                      <option key={c.id} value={c.id}>
                        Crawl #{c.id} ({c.overall_score})
                      </option>
                    ))}
                  </select>
                  <span>vs Target:</span>
                  <select
                    value={targetCrawlId || diff.target_crawl.id}
                    onChange={(e) => setTargetCrawlId(e.target.value)}
                    className="h-8 px-2.5 rounded-lg border border-border bg-surface font-mono"
                  >
                    {diff.available_crawls.map((c: any) => (
                      <option key={c.id} value={c.id}>
                        Crawl #{c.id} ({c.overall_score})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="flex flex-wrap gap-2">
                  <Badge variant="success">Fixed: {diff.fixed_count}</Badge>
                  <Badge variant="error">New: {diff.new_count}</Badge>
                  <Badge variant="neutral">Persisting: {diff.persisting_count}</Badge>
                </div>
              </Card>

              <div className="grid grid-cols-2 sm:grid-cols-6 gap-3">
                {Object.entries(diff.score_deltas).map(([k, delta]: any) => (
                  <Card key={k} className="p-3.5 text-center">
                    <p className="text-[11px] capitalize text-muted">{k}</p>
                    <p
                      className={`font-mono font-bold text-lg mt-1 ${
                        delta > 0 ? "text-success" : delta < 0 ? "text-error" : "text-ink"
                      }`}
                    >
                      {delta === null ? "N/A" : delta > 0 ? `+${delta}` : delta}
                    </p>
                  </Card>
                ))}
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <Card className="p-4">
                  <h3 className="font-display font-bold text-sm text-success mb-3">
                    Fixed Issues ({diff.fixed_count})
                  </h3>
                  <div className="space-y-2 max-h-64 overflow-y-auto text-xs">
                    {diff.fixed_issues.map((item: any, idx: number) => (
                      <div key={idx} className="p-2.5 rounded-lg bg-success/5 border border-success/20">
                        <span className="font-mono font-semibold">{item.rule_id}</span> · {item.title}
                        <p className="font-mono text-[11px] text-muted truncate">{item.affected_url || "Site-wide"}</p>
                      </div>
                    ))}
                    {diff.fixed_issues.length === 0 && <p className="text-muted">No fixed issues between these crawls.</p>}
                  </div>
                </Card>

                <Card className="p-4">
                  <h3 className="font-display font-bold text-sm text-error mb-3">
                    Newly Introduced ({diff.new_count})
                  </h3>
                  <div className="space-y-2 max-h-64 overflow-y-auto text-xs">
                    {diff.new_issues.map((item: any, idx: number) => (
                      <div key={idx} className="p-2.5 rounded-lg bg-error/5 border border-error/20">
                        <span className="font-mono font-semibold">{item.rule_id}</span> · {item.title}
                        <p className="font-mono text-[11px] text-muted truncate">{item.affected_url || "Site-wide"}</p>
                      </div>
                    ))}
                    {diff.new_issues.length === 0 && <p className="text-muted">No new regressions detected.</p>}
                  </div>
                </Card>
              </div>
            </>
          )}
        </TabsContent>
      </Tabs>

      {/* Slide-Over Issue Inspector & AI Fix Drawer */}
      <SlideOverDrawer
        open={!!selectedIssue}
        onClose={() => setSelectedIssue(null)}
        title={selectedIssue ? `${selectedIssue.rule_id} — ${selectedIssue.title}` : ""}
        subtitle={selectedIssue?.affected_url || "Site-wide"}
      >
        {selectedIssue && (
          <div className="space-y-4 text-xs">
            <div className="flex flex-wrap gap-2">
              <Badge variant={selectedIssue.severity === "critical" ? "error" : "warning"}>
                {selectedIssue.severity}
              </Badge>
              <Badge variant="indigo">{selectedIssue.category}</Badge>
              {selectedIssue.evidence && <Badge>{selectedIssue.evidence}</Badge>}
            </div>

            <div>
              <h4 className="font-semibold text-ink mb-1">Finding Details</h4>
              <p className="text-muted leading-relaxed">{selectedIssue.description}</p>
            </div>

            <div className="p-3.5 rounded-xl bg-lavender/50 border border-indigo/15">
              <h4 className="font-semibold text-indigo mb-1">Deterministic Recommendation</h4>
              <p className="text-ink leading-relaxed">{selectedIssue.recommendation}</p>
            </div>

            <div className="pt-2 border-t border-border space-y-3">
              <div className="flex items-center justify-between">
                <span className="font-display font-bold text-sm text-ink">AI Remediation Plan</span>
                <Button
                  size="sm"
                  onClick={() => fixWithAi.mutate(selectedIssue.id)}
                  disabled={fixWithAi.isPending}
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  {fixWithAi.isPending ? "Generating Fix..." : "Generate AI Fix"}
                </Button>
              </div>

              {aiFixText && (
                <div className="p-4 rounded-xl bg-surface-muted border border-border">
                  <MarkdownRenderer content={aiFixText} />
                </div>
              )}
            </div>
          </div>
        )}
      </SlideOverDrawer>
    </div>
  );
}
