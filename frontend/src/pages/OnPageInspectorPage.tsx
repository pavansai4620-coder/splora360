import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  createColumnHelper,
  flexRender,
  getCoreRowModel,
  getSortedRowModel,
  SortingState,
  useReactTable,
} from "@tanstack/react-table";
import { ArrowUpDown, FileSearch } from "lucide-react";

import { Badge, Card, EmptyState, Input } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { scoreColor } from "@/lib/utils";
import { useUIStore } from "@/stores/uiStore";

interface CrawledPageRow {
  id: number;
  final_url: string;
  path: string;
  status_code: number;
  title: string | null;
  title_length: number;
  meta_description: string | null;
  meta_description_length: number;
  canonical_url: string | null;
  h1_count: number;
  h1_text: string | null;
  headings_json: Record<string, string[]> | null;
  word_count: number;
  text_to_html_ratio: number;
  readability_score: number | null;
  images_count: number;
  images_missing_alt: number;
  internal_links_count: number;
  external_links_count: number;
  has_og_tags: boolean;
  has_twitter_tags: boolean;
  has_schema_jsonld: boolean;
  schema_types_json: string[] | null;
  page_score: number | null;
}

const columnHelper = createColumnHelper<CrawledPageRow>();

export function OnPageInspectorPage() {
  const activeProjectId = useUIStore((s) => s.activeProjectId);
  const [search, setSearch] = useState("");
  const [sorting, setSorting] = useState<SortingState>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);

  const { data: overview } = useQuery({
    queryKey: ["project-overview", activeProjectId],
    queryFn: () => apiFetch<any>(`/projects/${activeProjectId}/overview`),
    enabled: !!activeProjectId,
  });

  const jobId = overview?.latest_completed_crawl?.id;

  const { data: pages = [] } = useQuery({
    queryKey: ["crawl-pages", jobId, search],
    queryFn: () =>
      apiFetch<CrawledPageRow[]>(
        `/crawls/${jobId}/pages${search ? `?search=${encodeURIComponent(search)}` : ""}`
      ),
    enabled: !!jobId,
  });

  const columns = useMemo(
    () => [
      columnHelper.accessor("path", {
        header: "Page Path",
        cell: (info) => (
          <div className="max-w-[240px]">
            <p className="font-mono text-xs text-indigo truncate">{info.getValue()}</p>
            <p className="text-[11px] text-muted truncate">{info.row.original.title || "(No title)"}</p>
          </div>
        ),
      }),
      columnHelper.accessor("status_code", {
        header: "Status",
        cell: (info) => (
          <Badge variant={info.getValue() < 300 ? "success" : info.getValue() < 400 ? "warning" : "error"}>
            {info.getValue()}
          </Badge>
        ),
      }),
      columnHelper.accessor("word_count", {
        header: "Words",
        cell: (info) => <span className="font-mono tabular-nums">{info.getValue()}</span>,
      }),
      columnHelper.accessor("images_missing_alt", {
        header: "Missing Alt",
        cell: (info) => <span className="font-mono tabular-nums">{info.getValue()}</span>,
      }),
      columnHelper.accessor("page_score", {
        header: "Score",
        cell: (info) => (
          <span className={`font-mono font-bold tabular-nums ${scoreColor(info.getValue())}`}>
            {info.getValue() ?? "—"}
          </span>
        ),
      }),
    ],
    []
  );

  const table = useReactTable({
    data: pages,
    columns,
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
  });

  const selectedPage = pages.find((p) => p.id === selectedId) || pages[0] || null;

  if (!jobId) {
    return (
      <EmptyState
        icon={FileSearch}
        title="No crawled pages to inspect"
        description="Run a website crawl to inspect page titles, meta descriptions, heading trees, schema markup, and content density."
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-ink">On-Page SEO Inspector</h1>
          <p className="text-xs text-muted mt-1">
            Inspect extracted DOM metadata, heading hierarchy, and page-level health scores
          </p>
        </div>
        <div className="w-full sm:w-72">
          <Input
            placeholder="Filter by URL or title..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <Card className="lg:col-span-7 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                {table.getHeaderGroups().map((hg) => (
                  <tr key={hg.id} className="border-b border-border bg-surface-muted/60 text-muted">
                    {hg.headers.map((h) => (
                      <th
                        key={h.id}
                        className="py-2.5 px-3.5 cursor-pointer select-none"
                        onClick={h.column.getToggleSortingHandler()}
                      >
                        <div className="inline-flex items-center gap-1">
                          {flexRender(h.column.columnDef.header, h.getContext())}
                          <ArrowUpDown className="w-3 h-3" />
                        </div>
                      </th>
                    ))}
                  </tr>
                ))}
              </thead>
              <tbody>
                {table.getRowModel().rows.map((row) => (
                  <tr
                    key={row.id}
                    onClick={() => setSelectedId(row.original.id)}
                    className={`border-b border-border/60 cursor-pointer transition ${
                      selectedPage?.id === row.original.id
                        ? "bg-lavender/50"
                        : "hover:bg-surface-muted/50"
                    }`}
                  >
                    {row.getVisibleCells().map((cell) => (
                      <td key={cell.id} className="py-2.5 px-3.5">
                        {flexRender(cell.column.columnDef.cell, cell.getContext())}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        {selectedPage && (
          <Card className="lg:col-span-5 p-5 space-y-4">
            <div>
              <div className="flex items-center justify-between gap-2">
                <Badge variant="indigo">Inspector</Badge>
                <span className={`font-mono font-bold text-lg ${scoreColor(selectedPage.page_score)}`}>
                  {selectedPage.page_score}/100
                </span>
              </div>
              <p className="font-mono text-xs text-indigo break-all mt-2">{selectedPage.final_url}</p>
            </div>

            <div className="space-y-3 text-xs border-t border-border pt-3">
              <div>
                <div className="flex justify-between text-muted mb-0.5">
                  <span>Title Tag</span>
                  <span className="font-mono">{selectedPage.title_length} chars</span>
                </div>
                <p className="font-medium text-ink">{selectedPage.title || "Missing"}</p>
              </div>

              <div>
                <div className="flex justify-between text-muted mb-0.5">
                  <span>Meta Description</span>
                  <span className="font-mono">{selectedPage.meta_description_length} chars</span>
                </div>
                <p className="text-ink">{selectedPage.meta_description || "Missing"}</p>
              </div>

              <div>
                <span className="text-muted block mb-0.5">Canonical URL</span>
                <p className="font-mono text-[11px] break-all text-ink">
                  {selectedPage.canonical_url || "Missing"}
                </p>
              </div>

              <div className="grid grid-cols-3 gap-2 pt-1">
                <div className="p-2.5 rounded-lg bg-surface-muted">
                  <p className="text-[11px] text-muted">Words</p>
                  <p className="font-mono font-bold text-sm">{selectedPage.word_count}</p>
                </div>
                <div className="p-2.5 rounded-lg bg-surface-muted">
                  <p className="text-[11px] text-muted">Text/HTML</p>
                  <p className="font-mono font-bold text-sm">{selectedPage.text_to_html_ratio}%</p>
                </div>
                <div className="p-2.5 rounded-lg bg-surface-muted">
                  <p className="text-[11px] text-muted">Readability</p>
                  <p className="font-mono font-bold text-sm">
                    {selectedPage.readability_score ?? "N/A"}
                  </p>
                </div>
              </div>

              <div>
                <span className="text-muted block mb-1">Structured Data & Social</span>
                <div className="flex flex-wrap gap-1.5">
                  <Badge variant={selectedPage.has_og_tags ? "success" : "neutral"}>
                    Open Graph {selectedPage.has_og_tags ? "✓" : "✗"}
                  </Badge>
                  <Badge variant={selectedPage.has_twitter_tags ? "success" : "neutral"}>
                    Twitter {selectedPage.has_twitter_tags ? "✓" : "✗"}
                  </Badge>
                  <Badge variant={selectedPage.has_schema_jsonld ? "indigo" : "neutral"}>
                    JSON-LD {selectedPage.schema_types_json?.join(", ") || "None"}
                  </Badge>
                </div>
              </div>

              {selectedPage.headings_json && (
                <div>
                  <span className="text-muted block mb-1">Headings Structure</span>
                  <div className="max-h-40 overflow-y-auto space-y-1 bg-surface-muted p-2.5 rounded-lg font-mono text-[11px]">
                    {(["h1", "h2", "h3"] as const).map((lvl) =>
                      (selectedPage.headings_json?.[lvl] || []).map((txt, idx) => (
                        <div key={`${lvl}-${idx}`} className="truncate">
                          <span className="text-indigo font-bold uppercase mr-2">{lvl}</span>
                          {txt}
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>
          </Card>
        )}
      </div>
    </div>
  );
}
