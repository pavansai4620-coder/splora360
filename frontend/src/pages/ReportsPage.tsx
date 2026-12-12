import { useState } from "react";
import { FileDown, FileSpreadsheet, FileText, Table } from "lucide-react";

import { Button, Card, EmptyState, ErrorBanner } from "@/components/ui/primitives";
import { downloadBlob } from "@/lib/api";
import { useUIStore } from "@/stores/uiStore";

export function ReportsPage() {
  const activeProjectId = useUIStore((s) => s.activeProjectId);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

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

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-ink">Reports & Data Exports</h1>
        <p className="text-xs text-muted mt-1">
          Generate executive PDFs (ReportLab), multi-sheet Excel workbooks (OpenPyXL), and raw CSV datasets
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
              Branded Splora360 PDF including 5-pillar scores, top 25 audit findings, extracted keywords, and competitor benchmarks.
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
              Styled multi-tab workbook covering Summary, Crawled Pages, SEO Issues, Keywords, Competitors, and GSC data.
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
    </div>
  );
}
