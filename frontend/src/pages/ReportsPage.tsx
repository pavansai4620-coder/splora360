import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Copy, ExternalLink, FileDown, FileSpreadsheet, FileText, Palette, Share2, Table, Trash2 } from "lucide-react";

import { Badge, Button, Card, EmptyState, ErrorBanner, Input } from "@/components/ui/primitives";
import { apiFetch, downloadBlob } from "@/lib/api";
import { toast } from "@/stores/toastStore";
import { useUIStore } from "@/stores/uiStore";

export function ReportsPage() {
  const activeProjectId = useUIStore((s) => s.activeProjectId);
  const qc = useQueryClient();
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [brandName, setBrandName] = useState("");
  const [brandColor, setBrandColor] = useState("");

  const { data: project } = useQuery({
    queryKey: ["project-reports-meta", activeProjectId],
    queryFn: () => apiFetch<any>(`/projects/${activeProjectId}`),
    enabled: !!activeProjectId,
  });

  const { data: shareInfo } = useQuery({
    queryKey: ["project-share-link", activeProjectId],
    queryFn: () => apiFetch<any>(`/projects/${activeProjectId}/share-link`),
    enabled: !!activeProjectId,
  });

  const createShare = useMutation({
    mutationFn: () => apiFetch<any>(`/projects/${activeProjectId}/share-link`, { method: "POST" }),
    onSuccess: () => {
      toast.success("Public client share link ready");
      qc.invalidateQueries({ queryKey: ["project-share-link", activeProjectId] });
    },
    onError: (e: any) => toast.error("Failed to create share link", e.message),
  });

  const revokeShare = useMutation({
    mutationFn: () => apiFetch<any>(`/projects/${activeProjectId}/share-link`, { method: "DELETE" }),
    onSuccess: () => {
      toast.info("Client share link revoked");
      qc.invalidateQueries({ queryKey: ["project-share-link", activeProjectId] });
    },
  });

  const saveBranding = useMutation({
    mutationFn: () =>
      apiFetch<any>(`/projects/${activeProjectId}`, {
        method: "PUT",
        body: JSON.stringify({
          brand_name: (brandName || project?.brand_name || "").trim() || undefined,
          brand_color: (brandColor || project?.brand_color || "#5146D8").trim(),
        }),
      }),
    onSuccess: () => {
      toast.success("White-label branding updated", "Applied to PDF reports and client share links.");
      qc.invalidateQueries({ queryKey: ["project-reports-meta", activeProjectId] });
    },
    onError: (e: any) => toast.error("Failed to save branding", e.message),
  });

  if (!activeProjectId) {
    return (
      <EmptyState
        icon={FileDown}
        title="Select a project"
        description="Choose a project to export branded PDF audit reports, multi-sheet Excel workbooks, or UTF-8 CSV files."
      />
    );
  }

  const handleDownload = async (key: string, path: string, fallback: string) => {
    setBusy(key);
    setError(null);
    try {
      await downloadBlob(path, fallback);
    } catch (e: any) {
      setError(e.message || "Export failed");
    } finally {
      setBusy(null);
    }
  };

  const shareUrl = shareInfo?.token ? `${window.location.origin}/share/${shareInfo.token}` : "";

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-ink">Reports, White-Label & Client Sharing</h1>
        <p className="text-xs text-muted mt-1">
          Generate executive PDFs, multi-sheet Excel workbooks, CSV exports, and read-only client audit links
        </p>
      </div>

      {error && <ErrorBanner message={error} />}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <Card className="p-6 flex flex-col justify-between">
          <div>
            <div className="w-10 h-10 rounded-xl bg-lavender text-indigo flex items-center justify-center mb-4">
              <FileText className="w-5 h-5" />
            </div>
            <h2 className="font-display font-bold text-base text-ink">Executive PDF Report</h2>
            <p className="text-xs text-muted mt-1.5 leading-relaxed">
              White-labeled PDF including 5-pillar SEO scores, AEO · GEO · E-E-A-T readiness, and top audit findings.
            </p>
          </div>
          <Button
            className="mt-5 w-full"
            disabled={busy === "pdf"}
            onClick={() => handleDownload("pdf", `/projects/${activeProjectId}/reports/pdf`, "splora360-report.pdf")}
          >
            <FileDown className="w-4 h-4" />
            {busy === "pdf" ? "Generating PDF..." : "Download PDF"}
          </Button>
        </Card>

        <Card className="p-6 flex flex-col justify-between">
          <div>
            <div className="w-10 h-10 rounded-xl bg-success/10 text-success flex items-center justify-center mb-4">
              <FileSpreadsheet className="w-5 h-5" />
            </div>
            <h2 className="font-display font-bold text-base text-ink">Full Audit Excel (.xlsx)</h2>
            <p className="text-xs text-muted mt-1.5 leading-relaxed">
              Multi-tab workbook covering Summary (SEO + AEO + GEO), Pages, Issues, Keywords, Competitors, and GSC data.
            </p>
          </div>
          <Button
            variant="secondary"
            className="mt-5 w-full"
            disabled={busy === "xlsx"}
            onClick={() => handleDownload("xlsx", `/projects/${activeProjectId}/reports/xlsx`, "splora360-audit.xlsx")}
          >
            <FileDown className="w-4 h-4" />
            {busy === "xlsx" ? "Generating XLSX..." : "Download Excel"}
          </Button>
        </Card>

        <Card className="p-6 flex flex-col justify-between">
          <div>
            <div className="w-10 h-10 rounded-xl bg-info/10 text-info flex items-center justify-center mb-4">
              <Table className="w-5 h-5" />
            </div>
            <h2 className="font-display font-bold text-base text-ink">Raw CSV Datasets</h2>
            <p className="text-xs text-muted mt-1.5 leading-relaxed">
              Export clean UTF-8 CSV tables for downstream BI tools, spreadsheets, or custom pipelines.
            </p>
          </div>
          <div className="grid grid-cols-3 gap-2 mt-5">
            {(["issues", "pages", "keywords"] as const).map((ds) => (
              <Button
                key={ds}
                variant="lavender"
                size="sm"
                disabled={busy === ds}
                onClick={() =>
                  handleDownload(ds, `/projects/${activeProjectId}/reports/csv?dataset=${ds}`, `splora360-${ds}.csv`)
                }
              >
                {ds}
              </Button>
            ))}
          </div>
        </Card>
      </div>

      {/* White-Label Agency Branding + Shareable Client Audit Link */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card className="p-5 space-y-4">
          <div className="flex items-center gap-2">
            <Palette className="w-4 h-4 text-indigo" />
            <h2 className="font-display font-bold text-sm text-ink">White-Label Agency Branding</h2>
          </div>
          <p className="text-xs text-muted">
            Customize the agency name and accent color rendered inside exported PDF headers and public client links.
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div className="sm:col-span-2">
              <label className="block text-xs font-medium text-ink mb-1">Agency / Brand Name</label>
              <Input
                value={brandName || project?.brand_name || ""}
                onChange={(e) => setBrandName(e.target.value)}
                placeholder="e.g. Push Digital Agency"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-ink mb-1">Brand Accent Color</label>
              <Input
                value={brandColor || project?.brand_color || "#5146D8"}
                onChange={(e) => setBrandColor(e.target.value)}
                placeholder="#5146D8"
              />
            </div>
          </div>
          <Button onClick={() => saveBranding.mutate()} disabled={saveBranding.isPending}>
            {saveBranding.isPending ? "Saving..." : "Save Branding"}
          </Button>
        </Card>

        <Card className="p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Share2 className="w-4 h-4 text-indigo" />
              <h2 className="font-display font-bold text-sm text-ink">Client Shareable Read-Only Link</h2>
            </div>
            <Badge variant={shareInfo?.active ? "success" : "neutral"}>
              {shareInfo?.active ? "Active" : "Not Created"}
            </Badge>
          </div>
          <p className="text-xs text-muted">
            Share a public read-only link so clients or teammates can inspect Splora Orbit, AEO/GEO scores, and Top Fixes without signing in.
          </p>
          {shareInfo?.active && shareUrl ? (
            <div className="space-y-3">
              <Input readOnly value={shareUrl} className="font-mono text-xs" />
              <div className="flex flex-wrap gap-2">
                <Button
                  size="sm"
                  onClick={() => {
                    navigator.clipboard.writeText(shareUrl);
                    toast.success("Copied client share link");
                  }}
                >
                  <Copy className="w-3.5 h-3.5" /> Copy URL
                </Button>
                <a href={`/share/${shareInfo.token}`} target="_blank" rel="noreferrer">
                  <Button size="sm" variant="secondary">
                    <ExternalLink className="w-3.5 h-3.5" /> Open Preview
                  </Button>
                </a>
                <Button size="sm" variant="danger" onClick={() => revokeShare.mutate()}>
                  <Trash2 className="w-3.5 h-3.5" /> Revoke
                </Button>
              </div>
            </div>
          ) : (
            <Button onClick={() => createShare.mutate()} disabled={createShare.isPending}>
              {createShare.isPending ? "Generating Link..." : "Generate Shareable Client Link"}
            </Button>
          )}
        </Card>
      </div>
    </div>
  );
}
