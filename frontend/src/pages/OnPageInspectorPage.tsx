import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  createColumnHelper,
  flexRender,
  getCoreRowModel,
  getSortedRowModel,
  SortingState,
  useReactTable,
} from "@tanstack/react-table";
import { ArrowUpDown, Code2, Copy, FileSearch, Monitor, Smartphone } from "lucide-react";

import { Badge, Button, Card, EmptyState, Input, Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { scoreColor } from "@/lib/utils";
import { toast } from "@/stores/toastStore";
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
  const [serpDevice, setSerpDevice] = useState<"desktop" | "mobile">("desktop");
  const [draftTitle, setDraftTitle] = useState("");
  const [draftDesc, setDraftDesc] = useState("");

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

  const selectedPage = pages.find((p) => p.id === selectedId) || pages[0] || null;

  useEffect(() => {
    if (selectedPage) {
      setDraftTitle(selectedPage.title || "");
      setDraftDesc(selectedPage.meta_description || "");
    }
  }, [selectedPage?.id]);

  const { data: schemaTemplate } = useQuery({
    queryKey: ["page-schema", jobId, selectedPage?.id],
    queryFn: () => apiFetch<any>(`/crawls/${jobId}/pages/${selectedPage!.id}/schema-template`),
    enabled: !!jobId && !!selectedPage?.id,
  });

  const columns = useMemo(
    () => [
      columnHelper.accessor("path", {
        header: "Page Path",
        cell: (info) => (
          <div className="max-w-[230px]">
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

  if (!jobId) {
    return (
      <EmptyState
        icon={FileSearch}
        title="No crawled pages to inspect"
        description="Run a website crawl to inspect page titles, SERP snippets, heading trees, schema markup, and content density."
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-ink">On-Page Inspector & SERP Simulator</h1>
          <p className="text-xs text-muted mt-1">
            Inspect DOM metadata, test Google SERP snippet length, and generate JSON-LD schema
          </p>
        </div>
        <div className="w-full sm:w-72">
          <Input placeholder="Filter by URL or title..." value={search} onChange={(e) => setSearch(e.target.value)} />
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <Card className="lg:col-span-6 overflow-hidden">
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
                      selectedPage?.id === row.original.id ? "bg-lavender/50" : "hover:bg-surface-muted/50"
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
          <Card className="lg:col-span-6 p-5 space-y-4">
            <div className="flex items-center justify-between gap-2">
              <p className="font-mono text-xs text-indigo break-all">{selectedPage.final_url}</p>
              <span className={`font-mono font-bold text-lg shrink-0 ${scoreColor(selectedPage.page_score)}`}>
                {selectedPage.page_score}/100
              </span>
            </div>

            <Tabs defaultValue="inspector">
              <TabsList>
                <TabsTrigger value="inspector">DOM Details</TabsTrigger>
                <TabsTrigger value="serp">SERP Simulator</TabsTrigger>
                <TabsTrigger value="schema">JSON-LD Schema</TabsTrigger>
              </TabsList>

              <TabsContent value="inspector" className="mt-4 space-y-3 text-xs">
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
                    <p className="font-mono font-bold text-sm">{selectedPage.readability_score ?? "N/A"}</p>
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
                    <span className="text-muted block mb-1">Headings Tree</span>
                    <div className="max-h-36 overflow-y-auto space-y-1 bg-surface-muted p-2.5 rounded-lg font-mono text-[11px]">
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
              </TabsContent>

              <TabsContent value="serp" className="mt-4 space-y-4 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-ink">Live Google Snippet Sandbox</span>
                  <div className="flex gap-1">
                    <Button
                      size="sm"
                      variant={serpDevice === "desktop" ? "lavender" : "ghost"}
                      onClick={() => setSerpDevice("desktop")}
                    >
                      <Monitor className="w-3.5 h-3.5" /> Desktop
                    </Button>
                    <Button
                      size="sm"
                      variant={serpDevice === "mobile" ? "lavender" : "ghost"}
                      onClick={() => setSerpDevice("mobile")}
                    >
                      <Smartphone className="w-3.5 h-3.5" /> Mobile
                    </Button>
                  </div>
                </div>

                <div
                  className={`p-4 rounded-xl border border-border bg-white text-[#1a0dab] dark:bg-[#111528] ${
                    serpDevice === "mobile" ? "max-w-[360px]" : "w-full"
                  }`}
                >
                  <p className="text-[11px] text-[#202124] dark:text-muted font-sans truncate">
                    {selectedPage.final_url}
                  </p>
                  <p className="text-[17px] font-medium text-[#1a0dab] dark:text-[#8ab4f8] leading-snug mt-0.5 line-clamp-1">
                    {draftTitle || "(Missing Page Title)"}
                  </p>
                  <p className="text-[12px] text-[#4d5156] dark:text-[#bdc1c6] mt-1 line-clamp-2 leading-relaxed">
                    {draftDesc || "Add a compelling 120–155 character meta description to preview your search snippet."}
                  </p>
                </div>

                <div className="space-y-3">
                  <div>
                    <div className="flex justify-between mb-1">
                      <label className="font-semibold text-ink">Test Title Rewrite</label>
                      <span
                        className={`font-mono ${
                          draftTitle.length > 60 || draftTitle.length < 30 ? "text-warning" : "text-success"
                        }`}
                      >
                        {draftTitle.length} / 60 chars
                      </span>
                    </div>
                    <Input value={draftTitle} onChange={(e) => setDraftTitle(e.target.value)} />
                  </div>

                  <div>
                    <div className="flex justify-between mb-1">
                      <label className="font-semibold text-ink">Test Meta Description Rewrite</label>
                      <span
                        className={`font-mono ${
                          draftDesc.length > 160 || draftDesc.length < 70 ? "text-warning" : "text-success"
                        }`}
                      >
                        {draftDesc.length} / 160 chars
                      </span>
                    </div>
                    <textarea
                      rows={3}
                      value={draftDesc}
                      onChange={(e) => setDraftDesc(e.target.value)}
                      className="w-full p-2.5 rounded-lg border border-border bg-surface text-xs text-ink focus:outline-none focus:ring-2 focus:ring-indigo/25"
                    />
                  </div>
                </div>
              </TabsContent>

              <TabsContent value="schema" className="mt-4 space-y-3 text-xs">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-1.5 font-semibold text-ink">
                    <Code2 className="w-4 h-4 text-indigo" /> Recommended JSON-LD Snippet
                  </div>
                  <Button
                    size="sm"
                    variant="lavender"
                    onClick={() => {
                      const script = `<script type="application/ld+json">\n${JSON.stringify(
                        schemaTemplate,
                        null,
                        2
                      )}\n</script>`;
                      navigator.clipboard.writeText(script);
                      toast.success("Schema copied", "Paste into your page <head>.");
                    }}
                  >
                    <Copy className="w-3.5 h-3.5" /> Copy Script Tag
                  </Button>
                </div>
                <pre className="p-3.5 rounded-xl bg-bg border border-border font-mono text-[11px] overflow-x-auto text-ink">
                  {`<script type="application/ld+json">\n${JSON.stringify(schemaTemplate, null, 2)}\n</script>`}
                </pre>
              </TabsContent>
            </Tabs>
          </Card>
        )}
      </div>
    </div>
  );
}
