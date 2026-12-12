import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, Globe, Lock, Shield, XCircle } from "lucide-react";

import { Badge, Card, EmptyState, ProvenanceBadge } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { useUIStore } from "@/stores/uiStore";

export function DomainOverviewPage() {
  const activeProjectId = useUIStore((s) => s.activeProjectId);

  const { data: overview } = useQuery({
    queryKey: ["project-overview", activeProjectId],
    queryFn: () => apiFetch<any>(`/projects/${activeProjectId}/overview`),
    enabled: !!activeProjectId,
  });

  if (!activeProjectId) {
    return (
      <EmptyState
        icon={Globe}
        title="Select a project first"
        description="Choose or create a project to inspect domain infrastructure, SSL, robots.txt, sitemap, and technology signals."
      />
    );
  }

  const completed = overview?.latest_completed_crawl;
  const statusBreakdown: Record<string, number> = overview?.status_breakdown || {};

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-ink">Domain Overview</h1>
        <p className="text-xs text-muted mt-1">
          Infrastructure, TLS security, crawlability signals, and status distribution for{" "}
          <span className="font-mono text-indigo">{overview?.project?.domain}</span>
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Card className="p-5">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2 text-xs font-semibold text-ink">
              <Lock className="w-4 h-4 text-indigo" /> SSL / TLS Certificate
            </div>
            <ProvenanceBadge provenance={completed ? "measured" : "unavailable"} />
          </div>
          {completed?.ssl_valid ? (
            <div className="space-y-1">
              <div className="flex items-center gap-1.5 text-sm font-semibold text-success">
                <CheckCircle2 className="w-4 h-4" /> Valid Certificate
              </div>
              <p className="text-xs text-muted">Issuer: {completed.ssl_issuer || "Unknown"}</p>
              <p className="font-mono text-[11px] text-muted">Expires: {completed.ssl_expires_at || "N/A"}</p>
            </div>
          ) : (
            <div className="flex items-center gap-1.5 text-sm font-semibold text-muted">
              <XCircle className="w-4 h-4" /> {completed ? "Not HTTPS / Unverified" : "N/A"}
            </div>
          )}
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2 text-xs font-semibold text-ink">
              <Shield className="w-4 h-4 text-indigo" /> Crawl Directives
            </div>
            <ProvenanceBadge provenance={completed ? "measured" : "unavailable"} />
          </div>
          <div className="space-y-2 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-muted">robots.txt</span>
              <Badge variant={completed?.robots_txt_found ? "success" : "warning"}>
                {completed ? (completed.robots_txt_found ? "Found" : "Missing") : "N/A"}
              </Badge>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-muted">XML Sitemap</span>
              <Badge variant={completed?.sitemap_found ? "success" : "warning"}>
                {completed
                  ? completed.sitemap_found
                    ? `${completed.sitemap_urls_count ?? 0} URLs`
                    : "Missing"
                  : "N/A"}
              </Badge>
            </div>
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-semibold text-ink">Detected Technology Stack</span>
            <ProvenanceBadge provenance={completed ? "measured" : "unavailable"} />
          </div>
          {completed?.tech_stack_json?.length ? (
            <div className="flex flex-wrap gap-1.5">
              {completed.tech_stack_json.map((tech: string) => (
                <Badge key={tech} variant="indigo">
                  {tech}
                </Badge>
              ))}
            </div>
          ) : (
            <p className="text-xs text-muted">No technology fingerprints detected yet.</p>
          )}
        </Card>
      </div>

      <Card className="p-5">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="font-display font-bold text-base text-ink">HTTP Status Breakdown</h2>
            <p className="text-xs text-muted">Measured status codes from crawled URLs</p>
          </div>
          <ProvenanceBadge provenance={completed ? "measured" : "unavailable"} />
        </div>
        {Object.keys(statusBreakdown).length === 0 ? (
          <p className="text-xs text-muted">Run a site crawl to inspect HTTP status distribution.</p>
        ) : (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {Object.entries(statusBreakdown).map(([bucket, count]) => (
              <div key={bucket} className="p-4 rounded-xl bg-surface-muted border border-border">
                <p className="font-mono text-xs text-muted">{bucket}</p>
                <p className="font-display font-bold text-2xl text-ink tabular-nums mt-1">{count}</p>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
