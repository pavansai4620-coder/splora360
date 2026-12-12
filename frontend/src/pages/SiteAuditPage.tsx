import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import { CheckCircle2, ShieldCheck } from "lucide-react";

import {
  Badge,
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
            47 deterministic validation rules across Technical, Content, Performance, Links, and Indexability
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
        </TabsList>

        <TabsContent value="issues" className="mt-4">
          {issues.length === 0 ? (
            <Card className="p-8 text-center text-sm text-muted">
              No issues match the selected filters.
            </Card>
          ) : (
            <div className="space-y-3">
              {issues.map((iss) => (
                <Card key={iss.id} className="p-4">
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
                    {iss.evidence && (
                      <span className="font-mono text-[11px] px-2 py-0.5 rounded bg-surface-muted text-muted">
                        {iss.evidence}
                      </span>
                    )}
                  </div>
                  <p className="font-mono text-xs text-indigo mt-1.5 break-all">
                    {iss.affected_url || "Site-wide"}
                  </p>
                  <p className="text-xs text-muted mt-1.5">{iss.description}</p>
                  <div className="mt-2.5 px-3 py-2 rounded-lg bg-lavender/45 text-xs text-ink">
                    <span className="font-semibold text-indigo">Fix: </span>
                    {iss.recommendation}
                  </div>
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
      </Tabs>
    </div>
  );
}
