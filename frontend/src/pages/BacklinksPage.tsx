import { useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileDown, Info, Link2, Upload } from "lucide-react";

import { LinkGraphChart } from "@/components/charts/LinkGraphChart";
import { Badge, Button, Card, EmptyState, ErrorBanner, ProvenanceBadge } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { downloadCsvTemplate } from "@/lib/utils";
import { useUIStore } from "@/stores/uiStore";

export function BacklinksPage() {
  const activeProjectId = useUIStore((s) => s.activeProjectId);
  const qc = useQueryClient();
  const fileRef = useRef<HTMLInputElement | null>(null);
  const [error, setError] = useState<string | null>(null);

  const { data: backlinks } = useQuery({
    queryKey: ["backlinks", activeProjectId],
    queryFn: () => apiFetch<any>(`/projects/${activeProjectId}/backlinks`),
    enabled: !!activeProjectId,
  });

  const { data: graph } = useQuery({
    queryKey: ["internal-graph", activeProjectId],
    queryFn: () => apiFetch<any>(`/projects/${activeProjectId}/backlinks/internal-graph`),
    enabled: !!activeProjectId,
  });

  const { data: linkOpps } = useQuery({
    queryKey: ["link-opportunities", activeProjectId],
    queryFn: () => apiFetch<any>(`/projects/${activeProjectId}/link-opportunities`),
    enabled: !!activeProjectId,
  });

  const uploadCsv = useMutation({
    mutationFn: async (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      return apiFetch(`/projects/${activeProjectId}/backlinks/import`, {
        method: "POST",
        body: fd,
      });
    },
    onSuccess: () => {
      setError(null);
      qc.invalidateQueries({ queryKey: ["backlinks", activeProjectId] });
    },
    onError: (e: any) => setError(e.message),
  });

  if (!activeProjectId) {
    return (
      <EmptyState
        icon={Link2}
        title="Select a project"
        description="Analyze internal link equity and import external backlinks from Google Search Console or Bing Webmaster CSV."
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-ink">Link Profile & Partial Backlinks</h1>
          <p className="text-xs text-muted mt-1">
            Measured internal link equity graph + user-imported external backlinks
          </p>
        </div>

        <div className="flex items-center gap-2">
          <input
            ref={fileRef}
            type="file"
            accept=".csv"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) uploadCsv.mutate(f);
            }}
          />
          <Button
            variant="secondary"
            onClick={() =>
              downloadCsvTemplate("splora360-backlinks-template.csv", "source_url,target_url,anchor_text,rel_type")
            }
          >
            <FileDown className="w-4 h-4" />
            CSV Template
          </Button>
          <Button onClick={() => fileRef.current?.click()} disabled={uploadCsv.isPending}>
            <Upload className="w-4 h-4" />
            {uploadCsv.isPending ? "Importing..." : "Import Backlinks CSV"}
          </Button>
        </div>
      </div>

      {error && <ErrorBanner message={error} />}

      <Card className="p-4 border-info/30 bg-info/5 flex items-start gap-3 text-xs text-ink">
        <Info className="w-4 h-4 text-info shrink-0 mt-0.5" />
        <div>
          <span className="font-semibold">Honest Coverage Notice: </span>
          {backlinks?.notice ||
            "Global third-party backlink indices require paid subscriptions and are marked N/A. Upload a CSV (columns: source_url, target_url, anchor_text, rel_type) to inspect real external backlinks alongside your crawled internal link graph."}
        </div>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <Card className="lg:col-span-7 p-5">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h2 className="font-display font-bold text-sm text-ink">Internal Link Equity Graph</h2>
              <p className="text-xs text-muted">Iterative PageRank-style link equity across crawled URLs</p>
            </div>
            <ProvenanceBadge provenance={graph?.has_crawl ? "estimated" : "unavailable"} />
          </div>
          {graph?.has_crawl && graph.nodes.length > 0 ? (
            <LinkGraphChart nodes={graph.nodes} edges={graph.edges} />
          ) : (
            <div className="h-64 flex items-center justify-center text-xs text-muted border border-dashed border-border rounded-xl">
              Run a crawl to visualize internal link equity.
            </div>
          )}
        </Card>

        <Card className="lg:col-span-5 p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-display font-bold text-sm text-ink">External Backlinks Summary</h2>
            <ProvenanceBadge provenance={backlinks?.provenance || "unavailable"} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="p-3 rounded-xl bg-surface-muted">
              <p className="text-[11px] text-muted">Imported Links</p>
              <p className="font-mono font-bold text-xl mt-0.5">
                {backlinks?.total_imported || "N/A"}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-surface-muted">
              <p className="text-[11px] text-muted">Referring Domains</p>
              <p className="font-mono font-bold text-xl mt-0.5">
                {backlinks?.referring_domains ?? "N/A"}
              </p>
            </div>
          </div>

          <div>
            <h3 className="text-xs font-semibold text-ink mb-2">Top Crawled Anchor Texts</h3>
            <div className="space-y-1.5 max-h-48 overflow-y-auto">
              {(graph?.top_anchors || []).slice(0, 8).map((a: any) => (
                <div key={a.anchor} className="flex items-center justify-between text-xs py-1 border-b border-border/50">
                  <span className="truncate text-ink">{a.anchor}</span>
                  <Badge variant="neutral">{a.count}</Badge>
                </div>
              ))}
              {(!graph?.top_anchors || graph.top_anchors.length === 0) && (
                <p className="text-xs text-muted">No anchor data available yet.</p>
              )}
            </div>
          </div>
        </Card>
      </div>

      {linkOpps?.has_crawl && linkOpps.opportunities?.length > 0 && (
        <Card className="overflow-hidden">
          <div className="px-5 py-4 border-b border-border flex items-center justify-between">
            <div>
              <h2 className="font-display font-bold text-sm text-ink">
                Where to Add Internal Links (Equity Simulator)
              </h2>
              <p className="text-xs text-muted">
                High-equity crawled pages that currently do not link to under-linked pages
              </p>
            </div>
            <ProvenanceBadge provenance="estimated" />
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-border bg-surface-muted/60 text-muted">
                  <th className="py-2.5 px-4">Add Link From (Source)</th>
                  <th className="py-2.5 px-4">Source Equity</th>
                  <th className="py-2.5 px-4">Link To (Target)</th>
                  <th className="py-2.5 px-4">Target Inbound</th>
                  <th className="py-2.5 px-4">Suggested Anchor</th>
                  <th className="py-2.5 px-4">Impact</th>
                </tr>
              </thead>
              <tbody>
                {linkOpps.opportunities.slice(0, 12).map((op: any, idx: number) => (
                  <tr key={idx} className="border-b border-border/60 last:border-0">
                    <td className="py-2.5 px-4 font-mono text-indigo">{op.source_path}</td>
                    <td className="py-2.5 px-4 font-mono tabular-nums">{op.source_equity}</td>
                    <td className="py-2.5 px-4 font-mono text-ink">{op.target_path}</td>
                    <td className="py-2.5 px-4 font-mono tabular-nums">{op.target_inbound}</td>
                    <td className="py-2.5 px-4">{op.suggested_anchor}</td>
                    <td className="py-2.5 px-4">
                      <Badge variant={op.impact === "High" ? "success" : "indigo"}>{op.impact}</Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {backlinks?.records?.length > 0 && (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-border bg-surface-muted/60 text-muted">
                  <th className="py-2.5 px-4">Source Domain</th>
                  <th className="py-2.5 px-4">Source URL</th>
                  <th className="py-2.5 px-4">Target</th>
                  <th className="py-2.5 px-4">Anchor</th>
                  <th className="py-2.5 px-4">Rel</th>
                </tr>
              </thead>
              <tbody>
                {backlinks.records.map((r: any) => (
                  <tr key={r.id} className="border-b border-border/60 last:border-0">
                    <td className="py-2.5 px-4 font-semibold">{r.source_domain}</td>
                    <td className="py-2.5 px-4 font-mono text-indigo max-w-[240px] truncate">{r.source_url}</td>
                    <td className="py-2.5 px-4 font-mono max-w-[180px] truncate">{r.target_url}</td>
                    <td className="py-2.5 px-4">{r.anchor_text || "—"}</td>
                    <td className="py-2.5 px-4">
                      <Badge variant={r.is_nofollow ? "warning" : "success"}>{r.rel_type}</Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
