import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { CheckCircle2, FileCode2, Globe, Lock, Shield, XCircle } from "lucide-react";

import { BentoCard } from "@/components/ui/MotionPrimitives";
import { Badge, Button, Card, EmptyState, Input, ProvenanceBadge } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { useUIStore } from "@/stores/uiStore";

export function DomainOverviewPage() {
  const activeProjectId = useUIStore((s) => s.activeProjectId);
  const [testPath, setTestPath] = useState("/");
  const [userAgent, setUserAgent] = useState("*");

  const { data: overview } = useQuery({
    queryKey: ["project-overview", activeProjectId],
    queryFn: () => apiFetch<any>(`/projects/${activeProjectId}/overview`),
    enabled: !!activeProjectId,
  });

  const { data: sitemapHealth } = useQuery({
    queryKey: ["sitemap-health", activeProjectId],
    queryFn: () => apiFetch<any>(`/projects/${activeProjectId}/sitemap-health`),
    enabled: !!activeProjectId,
  });

  const robotsMutation = useMutation({
    mutationFn: () =>
      apiFetch<any>(`/projects/${activeProjectId}/robots-test`, {
        method: "POST",
        body: JSON.stringify({ path: testPath, user_agent: userAgent }),
      }),
  });

  if (!activeProjectId) {
    return (
      <EmptyState
        icon={Globe}
        title="Select a project first"
        description="Choose or create a project to inspect domain infrastructure, SSL, robots.txt tester, sitemap diff, and tech stack."
      />
    );
  }

  const completed = overview?.latest_completed_crawl;
  const statusBreakdown: Record<string, number> = overview?.status_breakdown || {};

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-ink">Domain Overview & Crawlability</h1>
        <p className="text-xs text-muted mt-1">
          Infrastructure, TLS security, Sitemap vs. Crawl validation, and live robots.txt tester for{" "}
          <span className="font-mono text-indigo">{overview?.project?.domain}</span>
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <BentoCard delay={0.03} className="p-5">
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
        </BentoCard>

        <BentoCard delay={0.06} className="p-5">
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
        </BentoCard>

        <BentoCard delay={0.09} className="p-5">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-semibold text-ink">Detected Technology Stack</span>
            <ProvenanceBadge provenance={completed ? "measured" : "unavailable"} />
          </div>
          {completed?.tech_stack_json?.length ? (
            <div className="flex flex-wrap gap-1.5">
              {completed.tech_stack_json.map((tech: string) => (
                <Badge key={tech} variant="indigo">{tech}</Badge>
              ))}
            </div>
          ) : (
            <p className="text-xs text-muted">No technology fingerprints detected yet.</p>
          )}
        </BentoCard>
      </div>

      {/* Robots.txt Tester & Sitemap Health */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <BentoCard delay={0.12} className="lg:col-span-6 p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="font-display font-bold text-sm text-ink">Interactive robots.txt Tester</h2>
              <p className="text-xs text-muted">Verify if Googlebot / Splora360Bot can crawl any URL path</p>
            </div>
            <FileCode2 className="w-4 h-4 text-indigo" />
          </div>

          <div className="flex flex-wrap gap-2">
            <Input
              className="flex-1 min-w-[180px]"
              value={testPath}
              onChange={(e) => setTestPath(e.target.value)}
              placeholder="/blog/ or /wp-admin/"
            />
            <Input
              className="w-32"
              value={userAgent}
              onChange={(e) => setUserAgent(e.target.value)}
              placeholder="User-Agent (*)"
            />
            <Button size="sm" onClick={() => robotsMutation.mutate()} disabled={robotsMutation.isPending}>
              Test Rule
            </Button>
          </div>

          {robotsMutation.data && (
            <div className="p-3.5 rounded-xl bg-surface-muted/70 border border-border text-xs space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="font-mono text-indigo truncate">{robotsMutation.data.tested_url}</span>
                <Badge variant={robotsMutation.data.allowed ? "success" : "error"}>
                  {robotsMutation.data.allowed ? "ALLOWED" : "BLOCKED"}
                </Badge>
              </div>
              <p className="text-muted">{robotsMutation.data.reason}</p>
            </div>
          )}

          {sitemapHealth?.robots_txt_content && (
            <pre className="p-3 rounded-xl bg-bg border border-border text-[11px] font-mono text-muted max-h-40 overflow-y-auto">
              {sitemapHealth.robots_txt_content}
            </pre>
          )}
        </BentoCard>

        <BentoCard delay={0.15} className="lg:col-span-6 p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="font-display font-bold text-sm text-ink">Sitemap vs. Crawl Diff</h2>
              <p className="text-xs text-muted">Compare XML sitemap URLs with discovered pages</p>
            </div>
            <ProvenanceBadge provenance={sitemapHealth?.has_crawl ? "measured" : "unavailable"} />
          </div>

          {sitemapHealth?.has_crawl ? (
            <div className="space-y-3 text-xs">
              <div className="grid grid-cols-3 gap-2">
                <div className="p-3 rounded-xl bg-surface-muted">
                  <p className="text-[11px] text-muted">Sitemap URLs</p>
                  <p className="font-mono font-bold text-lg">{sitemapHealth.sitemap_total}</p>
                </div>
                <div className="p-3 rounded-xl bg-surface-muted">
                  <p className="text-[11px] text-muted">Missing from Sitemap</p>
                  <p className="font-mono font-bold text-lg text-warning">
                    {sitemapHealth.crawled_missing_from_sitemap.length}
                  </p>
                </div>
                <div className="p-3 rounded-xl bg-surface-muted">
                  <p className="text-[11px] text-muted">4xx/5xx in Sitemap</p>
                  <p className="font-mono font-bold text-lg text-error">
                    {sitemapHealth.broken_in_sitemap.length}
                  </p>
                </div>
              </div>

              {sitemapHealth.crawled_missing_from_sitemap.length > 0 && (
                <div>
                  <p className="font-semibold text-ink mb-1">Indexable Pages Missing From XML Sitemap:</p>
                  <div className="max-h-28 overflow-y-auto space-y-1 font-mono text-[11px] text-muted">
                    {sitemapHealth.crawled_missing_from_sitemap.slice(0, 10).map((u: string) => (
                      <div key={u} className="truncate text-indigo">{u}</div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <p className="text-xs text-muted">Run a site crawl to compare sitemap.xml coverage.</p>
          )}
        </BentoCard>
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
