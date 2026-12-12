import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Accessibility,
  ArrowRightLeft,
  Code2,
  Copy,
  FileText,
  Globe,
  Link2Off,
  ServerCog,
  Terminal,
  UploadCloud,
  Webhook,
} from "lucide-react";

import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  ProvenanceBadge,
  Skeleton,
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { toast } from "@/stores/toastStore";
import { useUIStore } from "@/stores/uiStore";

export function DeepDiagnosticsPage() {
  const activeProjectId = useUIStore((s) => s.activeProjectId);
  const qc = useQueryClient();

  const [jsUrl, setJsUrl] = useState("");
  const [jsDiff, setJsDiff] = useState<any | null>(null);
  const [logReport, setLogReport] = useState<any | null>(null);
  const [webhookUrl, setWebhookUrl] = useState("");
  const [threshold, setThreshold] = useState("75");

  const { data: project } = useQuery({
    queryKey: ["project-detail-diag", activeProjectId],
    queryFn: () => apiFetch<any>(`/projects/${activeProjectId}`),
    enabled: !!activeProjectId,
  });

  const { data: diag, isLoading } = useQuery({
    queryKey: ["project-deep-diag", activeProjectId],
    queryFn: () => apiFetch<any>(`/projects/${activeProjectId}/deep-diagnostics`),
    enabled: !!activeProjectId,
  });

  const jsDiffMutation = useMutation({
    mutationFn: () =>
      apiFetch<any>(`/projects/${activeProjectId}/js-render-diff`, {
        method: "POST",
        body: JSON.stringify({ target_url: jsUrl.trim() || null }),
      }),
    onSuccess: (res) => setJsDiff(res),
    onError: (e: any) => toast.error("JS Render Diff failed", e.message),
  });

  const logUploadMutation = useMutation({
    mutationFn: (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      return apiFetch<any>(`/projects/${activeProjectId}/logs/analyze`, {
        method: "POST",
        body: fd,
      });
    },
    onSuccess: (res) => {
      setLogReport(res);
      toast.success("Server logs analyzed", `Scanned ${res.lines_scanned} lines.`);
    },
    onError: (e: any) => toast.error("Log upload failed", e.message),
  });

  const saveWebhookMutation = useMutation({
    mutationFn: () =>
      apiFetch<any>(`/projects/${activeProjectId}`, {
        method: "PUT",
        body: JSON.stringify({
          webhook_url: webhookUrl.trim() || project?.webhook_url || "",
          min_score_threshold: Number(threshold) || 75,
        }),
      }),
    onSuccess: () => {
      toast.success("Webhook & CI threshold saved");
      qc.invalidateQueries({ queryKey: ["project-detail-diag", activeProjectId] });
    },
    onError: (e: any) => toast.error("Failed to save settings", e.message),
  });

  const ciTokenMutation = useMutation({
    mutationFn: () =>
      apiFetch<any>(`/projects/${activeProjectId}/ci-token`, { method: "POST" }),
    onSuccess: () => {
      toast.success("Generated new CI/CD API Token");
      qc.invalidateQueries({ queryKey: ["project-detail-diag", activeProjectId] });
    },
    onError: (e: any) => toast.error("Token generation failed", e.message),
  });

  if (!activeProjectId) {
    return (
      <EmptyState
        icon={Terminal}
        title="Select a project to inspect deep diagnostics"
        description="Analyze redirects, broken outbound links, hreflang codes, WCAG accessibility, JS DOM rendering diffs, bot logs, and CI/CD webhooks."
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold text-ink">Deep Technical & Enterprise Suite</h1>
          <p className="text-xs text-muted mt-1">
            Redirect hops, broken outbound links, Schema.org & hreflang validator, WCAG media audit, JS Render Diff, Log Analyzer & CI Gate
          </p>
        </div>
        <ProvenanceBadge provenance="measured" />
      </div>

      <Tabs defaultValue="diagnostics" className="space-y-4">
        <TabsList>
          <TabsTrigger value="diagnostics">Crawl Diagnostics & WCAG</TabsTrigger>
          <TabsTrigger value="jsdiff">JS Render Diff</TabsTrigger>
          <TabsTrigger value="logs">Bot Log Analyzer</TabsTrigger>
          <TabsTrigger value="cicd">CI/CD Gate & Webhooks</TabsTrigger>
        </TabsList>

        {/* Tab 1: Crawl Diagnostics */}
        <TabsContent value="diagnostics" className="space-y-5">
          {isLoading ? (
            <Skeleton className="h-64 w-full" />
          ) : !diag?.has_crawl ? (
            <EmptyState
              icon={ArrowRightLeft}
              title="Run a site crawl first"
              description="Deep diagnostics populate automatically after a completed crawl."
            />
          ) : (
            <>
              <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
                <Card className="p-4">
                  <p className="text-[11px] text-muted flex items-center gap-1.5">
                    <ArrowRightLeft className="w-3.5 h-3.5 text-indigo" /> Redirect Hops
                  </p>
                  <p className="font-display text-2xl font-bold text-ink mt-1 tabular-nums">
                    {diag.redirects.length}
                  </p>
                </Card>
                <Card className="p-4">
                  <p className="text-[11px] text-muted flex items-center gap-1.5">
                    <Link2Off className="w-3.5 h-3.5 text-error" /> Broken Links (4xx/5xx)
                  </p>
                  <p className="font-display text-2xl font-bold text-ink mt-1 tabular-nums">
                    {diag.broken_links.length}
                  </p>
                </Card>
                <Card className="p-4">
                  <p className="text-[11px] text-muted flex items-center gap-1.5">
                    <Accessibility className="w-3.5 h-3.5 text-warning" /> Heading Skips
                  </p>
                  <p className="font-display text-2xl font-bold text-ink mt-1 tabular-nums">
                    {diag.accessibility_media.heading_skips}
                  </p>
                </Card>
                <Card className="p-4">
                  <p className="text-[11px] text-muted">Generic Anchors / Missing Aria</p>
                  <p className="font-display text-2xl font-bold text-ink mt-1 tabular-nums">
                    {diag.accessibility_media.generic_anchors + diag.accessibility_media.icon_links_missing_label}
                  </p>
                </Card>
                <Card className="p-4">
                  <p className="text-[11px] text-muted">Modern vs Legacy Images</p>
                  <p className="font-display text-lg font-bold text-ink mt-1 tabular-nums">
                    {diag.accessibility_media.modern_images} WebP · {diag.accessibility_media.legacy_images} JPG/PNG
                  </p>
                </Card>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                <Card className="p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h2 className="font-display text-sm font-bold text-ink">Redirect Chains</h2>
                    <Badge variant="neutral">{diag.redirects.length}</Badge>
                  </div>
                  {diag.redirects.length === 0 ? (
                    <p className="text-xs text-muted">No redirect chains detected during the last crawl.</p>
                  ) : (
                    <div className="max-h-64 overflow-auto space-y-2 text-xs">
                      {diag.redirects.map((r: any, idx: number) => (
                        <div key={idx} className="rounded-lg border border-border p-2.5 font-mono">
                          <p className="text-muted truncate">{r.url}</p>
                          <p className="text-indigo truncate">→ {r.final_url}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </Card>

                <Card className="p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h2 className="font-display text-sm font-bold text-ink">Broken Links (Internal & Outbound)</h2>
                    <Badge variant={diag.broken_links.length ? "error" : "success"}>
                      {diag.broken_links.length}
                    </Badge>
                  </div>
                  {diag.broken_links.length === 0 ? (
                    <p className="text-xs text-muted">Zero broken links found in crawled targets.</p>
                  ) : (
                    <div className="max-h-64 overflow-auto space-y-2 text-xs">
                      {diag.broken_links.map((b: any, idx: number) => (
                        <div key={idx} className="rounded-lg border border-error/25 bg-error/5 p-2.5 font-mono">
                          <div className="flex items-center justify-between">
                            <span className="font-semibold text-error">HTTP {b.status_code}</span>
                            <Badge variant="neutral">{b.is_internal ? "Internal" : "Outbound"}</Badge>
                          </div>
                          <p className="text-ink truncate mt-1">{b.target_url}</p>
                          <p className="text-muted truncate text-[11px]">Found on: {b.source_url}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </Card>

                <Card className="p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h2 className="font-display text-sm font-bold text-ink">Schema.org Missing Required Properties</h2>
                    <Code2 className="w-4 h-4 text-indigo" />
                  </div>
                  {diag.schema_validations.length === 0 ? (
                    <p className="text-xs text-muted">All sampled JSON-LD blocks include core properties.</p>
                  ) : (
                    <div className="space-y-2 text-xs">
                      {diag.schema_validations.map((s: any, idx: number) => (
                        <div key={idx} className="flex items-center justify-between rounded-lg border border-border px-3 py-2">
                          <div>
                            <p className="font-mono text-ink">{s.url}</p>
                            <p className="text-muted text-[11px]">{s.type}</p>
                          </div>
                          <Badge variant="warning">Missing: {s.missing.join(", ")}</Badge>
                        </div>
                      ))}
                    </div>
                  )}
                </Card>

                <Card className="p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h2 className="font-display text-sm font-bold text-ink">Local SEO & Hreflang Audit</h2>
                    <Globe className="w-4 h-4 text-indigo" />
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Badge variant={diag.local_seo.has_local_business_schema ? "success" : "neutral"}>
                      LocalBusiness JSON-LD: {diag.local_seo.has_local_business_schema ? "Found" : "Not Found"}
                    </Badge>
                    <Badge variant={diag.local_seo.phone_detected ? "success" : "neutral"}>
                      Phone Contact Pattern: {diag.local_seo.phone_detected ? "Detected" : "Not Detected"}
                    </Badge>
                    <Badge variant={diag.hreflang_issues.length === 0 ? "success" : "warning"}>
                      Hreflang Format Errors: {diag.hreflang_issues.length}
                    </Badge>
                  </div>
                  {diag.hreflang_issues.map((h: any, idx: number) => (
                    <div key={idx} className="rounded-lg border border-warning/30 bg-warning/10 p-2 text-xs">
                      <span className="font-mono font-semibold">{h.hreflang}</span> on {h.url} — {h.issue}
                    </div>
                  ))}
                </Card>
              </div>
            </>
          )}
        </TabsContent>

        {/* Tab 2: JS Render Diff */}
        <TabsContent value="jsdiff" className="space-y-4">
          <Card className="p-5 space-y-4">
            <div>
              <h2 className="font-display text-sm font-bold text-ink">
                JavaScript Rendering Diff (Raw HTML vs Playwright DOM)
              </h2>
              <p className="text-xs text-muted mt-0.5">
                Detects React/Next/SPA titles, headings, internal links, and JSON-LD injected only after JavaScript executes.
              </p>
            </div>
            <div className="flex flex-col sm:flex-row gap-2">
              <Input
                value={jsUrl}
                onChange={(e) => setJsUrl(e.target.value)}
                placeholder={project?.base_url || "https://example.com (defaults to project base URL)"}
              />
              <Button onClick={() => jsDiffMutation.mutate()} disabled={jsDiffMutation.isPending}>
                {jsDiffMutation.isPending ? "Rendering DOM..." : "Compare Raw vs Rendered"}
              </Button>
            </div>

            {jsDiff && (
              <div className="space-y-4 pt-2">
                {!jsDiff.playwright_available && (
                  <div className="rounded-lg border border-warning/30 bg-warning/10 p-3 text-xs text-warning">
                    Headless Chromium unavailable on this host ({jsDiff.error}). Showing Raw HTTPX snapshot below.
                  </div>
                )}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                  <div className="rounded-xl border border-border p-4 space-y-2 bg-surface-muted/30">
                    <p className="font-display font-bold text-ink">Raw HTML Response (HTTPX)</p>
                    <p><span className="text-muted">Title:</span> {jsDiff.raw?.title || "—"}</p>
                    <p><span className="text-muted">H1:</span> {jsDiff.raw?.h1 || "—"}</p>
                    <p><span className="text-muted">Word Count:</span> {jsDiff.raw?.word_count}</p>
                    <p><span className="text-muted">Internal Links:</span> {jsDiff.raw?.internal_links}</p>
                    <p><span className="text-muted">Schemas:</span> {(jsDiff.raw?.schema_types || []).join(", ") || "None"}</p>
                  </div>
                  {jsDiff.playwright_available && (
                    <div className="rounded-xl border border-indigo/30 p-4 space-y-2 bg-lavender/30">
                      <p className="font-display font-bold text-indigo">Playwright Executed DOM</p>
                      <p><span className="text-muted">Title:</span> {jsDiff.rendered?.title || "—"}</p>
                      <p><span className="text-muted">H1:</span> {jsDiff.rendered?.h1 || "—"}</p>
                      <p>
                        <span className="text-muted">Word Count:</span> {jsDiff.rendered?.word_count}{" "}
                        <Badge variant="indigo">+{jsDiff.diffs?.word_count_delta} JS words</Badge>
                      </p>
                      <p>
                        <span className="text-muted">Internal Links:</span> {jsDiff.rendered?.internal_links}{" "}
                        <Badge variant="indigo">+{jsDiff.diffs?.links_delta} JS links</Badge>
                      </p>
                      <p><span className="text-muted">JS-Only Schemas:</span> {(jsDiff.diffs?.js_only_schemas || []).join(", ") || "None"}</p>
                    </div>
                  )}
                </div>
              </div>
            )}
          </Card>
        </TabsContent>

        {/* Tab 3: Bot Log Analyzer */}
        <TabsContent value="logs" className="space-y-4">
          <Card className="p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="font-display text-sm font-bold text-ink">Bot & Crawl Budget Log Analyzer</h2>
                <p className="text-xs text-muted mt-0.5">
                  Upload Nginx, Apache, or Cloudflare access logs (or CSV) to visualize Googlebot, GPTBot, PerplexityBot & ClaudeBot crawl hits and 404/500 crawl waste.
                </p>
              </div>
              <label className="inline-flex items-center gap-2 cursor-pointer rounded-lg bg-indigo px-4 py-2 text-xs font-medium text-white hover:bg-indigo-hover">
                <UploadCloud className="w-4 h-4" />
                {logUploadMutation.isPending ? "Parsing..." : "Upload Server Log"}
                <input
                  type="file"
                  accept=".log,.txt,.csv"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) logUploadMutation.mutate(f);
                  }}
                />
              </label>
            </div>

            {logReport ? (
              <div className="space-y-4 pt-2">
                <div className="flex gap-3 flex-wrap">
                  <Badge variant="indigo">Lines Scanned: {logReport.lines_scanned}</Badge>
                  <Badge variant="success">Bot Hits Detected: {logReport.total_bot_hits}</Badge>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                  <div className="rounded-lg border border-border p-3 space-y-2">
                    <p className="font-semibold text-ink flex items-center gap-1.5">
                      <ServerCog className="w-3.5 h-3.5 text-indigo" /> Hits by Bot
                    </p>
                    {logReport.bots.map((b: any) => (
                      <div key={b.bot} className="flex justify-between">
                        <span className="font-mono">{b.bot}</span>
                        <span className="font-semibold tabular-nums">{b.hits}</span>
                      </div>
                    ))}
                  </div>
                  <div className="rounded-lg border border-border p-3 space-y-2">
                    <p className="font-semibold text-ink flex items-center gap-1.5">
                      <FileText className="w-3.5 h-3.5 text-success" /> Top Crawled URLs
                    </p>
                    {logReport.top_crawled_paths.map((u: any) => (
                      <div key={u.path} className="flex justify-between gap-2">
                        <span className="font-mono truncate">{u.path}</span>
                        <span className="tabular-nums">{u.hits}</span>
                      </div>
                    ))}
                  </div>
                  <div className="rounded-lg border border-error/25 bg-error/5 p-3 space-y-2">
                    <p className="font-semibold text-error">Crawl Waste (4xx/5xx)</p>
                    {logReport.crawl_waste_4xx_5xx.length === 0 ? (
                      <p className="text-muted">No 4xx/5xx bot hits found.</p>
                    ) : (
                      logReport.crawl_waste_4xx_5xx.map((w: any) => (
                        <div key={w.path} className="flex justify-between gap-2">
                          <span className="font-mono truncate">{w.path}</span>
                          <span className="font-semibold text-error tabular-nums">{w.hits}</span>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </div>
            ) : (
              <p className="text-xs text-muted">No log file uploaded in this session yet.</p>
            )}
          </Card>
        </TabsContent>

        {/* Tab 4: CI/CD Gate & Webhooks */}
        <TabsContent value="cicd" className="space-y-4">
          <Card className="p-5 space-y-4">
            <div className="flex items-center gap-2">
              <Webhook className="w-4 h-4 text-indigo" />
              <h2 className="font-display text-sm font-bold text-ink">
                Slack / Discord Alerts & CI/CD Deployment SEO Gate
              </h2>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="md:col-span-2">
                <label className="block text-xs font-medium text-ink mb-1">
                  Slack / Discord Webhook URL
                </label>
                <Input
                  value={webhookUrl || project?.webhook_url || ""}
                  onChange={(e) => setWebhookUrl(e.target.value)}
                  placeholder="https://hooks.slack.com/services/... or https://discord.com/api/webhooks/..."
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-ink mb-1">
                  Minimum Score Threshold
                </label>
                <Input
                  type="number"
                  min={0}
                  max={100}
                  value={threshold || String(project?.min_score_threshold ?? 75)}
                  onChange={(e) => setThreshold(e.target.value)}
                />
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button onClick={() => saveWebhookMutation.mutate()} disabled={saveWebhookMutation.isPending}>
                Save Webhook & Threshold
              </Button>
              <Button variant="secondary" onClick={() => ciTokenMutation.mutate()} disabled={ciTokenMutation.isPending}>
                {project?.ci_api_token ? "Rotate CI Token" : "Generate CI Token"}
              </Button>
            </div>

            {project?.ci_api_token && (
              <div className="rounded-lg border border-border bg-surface-muted p-3 space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-ink">GitHub Actions / Deploy Gate Command</span>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => {
                      const cmd = `curl -X POST "${window.location.origin.includes("localhost") ? "http://localhost:8000" : "https://splora360-backend.onrender.com"}/api/v1/ci/projects/${activeProjectId}/check" -H "X-CI-Token: ${project.ci_api_token}"`;
                      navigator.clipboard.writeText(cmd);
                      toast.success("Copied CI Gate cURL command");
                    }}
                  >
                    <Copy className="w-3.5 h-3.5" /> Copy
                  </Button>
                </div>
                <pre className="font-mono text-[11px] overflow-x-auto text-ink">
                  {`curl -X POST ".../api/v1/ci/projects/${activeProjectId}/check" -H "X-CI-Token: ${project.ci_api_token}"`}
                </pre>
              </div>
            )}
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
