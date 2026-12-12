import { useMemo, useState } from "react";
import * as d3 from "d3";
import { motion } from "framer-motion";

export interface SiteTreePageInput {
  id: number;
  path: string;
  final_url: string;
  status_code: number;
  page_score: number | null;
  word_count: number;
}

interface TreeNodeData {
  name: string;
  fullPath: string;
  page?: SiteTreePageInput;
  children?: TreeNodeData[];
}

function buildHierarchy(pages: SiteTreePageInput[], domain: string): TreeNodeData {
  const root: TreeNodeData = {
    name: domain || "/",
    fullPath: "/",
    children: [],
  };

  const homePage = pages.find((p) => (p.path || "/") === "/");
  if (homePage) {
    root.page = homePage;
  }

  for (const p of pages.slice(0, 75)) {
    const cleanPath = (p.path || "/").replace(/^\/+|\/+$/g, "");
    if (!cleanPath) continue;
    const parts = cleanPath.split("/").slice(0, 4);
    let cursor = root;
    let builtPath = "";
    parts.forEach((seg, idx) => {
      builtPath += `/${seg}`;
      cursor.children = cursor.children || [];
      let child = cursor.children.find((c) => c.name === seg);
      if (!child) {
        child = {
          name: seg.length > 22 ? `${seg.slice(0, 19)}...` : seg,
          fullPath: builtPath,
          children: [],
        };
        cursor.children.push(child);
      }
      if (idx === parts.length - 1) {
        child.page = p;
      }
      cursor = child;
    });
  }

  return root;
}

function scoreColor(page?: SiteTreePageInput) {
  if (!page) return "#8367EE";
  if (page.status_code >= 400) return "#EF4444";
  const s = page.page_score ?? 75;
  if (s >= 80) return "#10B981";
  if (s >= 60) return "#F59E0B";
  return "#EF4444";
}

export function SiteTreeChart({
  pages,
  domain,
}: {
  pages: SiteTreePageInput[];
  domain: string;
}) {
  const [hovered, setHovered] = useState<TreeNodeData | null>(null);

  const { nodes, links, height } = useMemo(() => {
    const data = buildHierarchy(pages, domain);
    const root = d3.hierarchy<TreeNodeData>(data);
    const leafCount = Math.max(4, root.leaves().length);
    const computedHeight = Math.min(540, Math.max(260, leafCount * 28));
    const treeLayout = d3.tree<TreeNodeData>().size([computedHeight - 40, 620]);
    const laidOut = treeLayout(root);
    return {
      nodes: laidOut.descendants(),
      links: laidOut.links(),
      height: computedHeight,
    };
  }, [pages, domain]);

  const linkGenerator = d3
    .linkHorizontal<d3.HierarchyPointLink<TreeNodeData>, d3.HierarchyPointNode<TreeNodeData>>()
    .x((d) => d.y + 80)
    .y((d) => d.x + 20);

  return (
    <div className="relative w-full overflow-x-auto rounded-lg border border-border bg-canvas/50 p-3">
      <svg viewBox={`0 0 820 ${height}`} className="min-w-[680px] w-full h-auto">
        <g>
          {links.map((lk, idx) => (
            <motion.path
              key={idx}
              initial={{ opacity: 0 }}
              animate={{ opacity: 0.55 }}
              transition={{ duration: 0.45, delay: Math.min(idx * 0.012, 0.4) }}
              d={linkGenerator(lk) || ""}
              fill="none"
              stroke="#94A3B8"
              strokeWidth={1.4}
            />
          ))}
          {nodes.map((n, idx) => {
            const fill = scoreColor(n.data.page);
            return (
              <g
                key={`${n.data.fullPath}-${idx}`}
                transform={`translate(${n.y + 80}, ${n.x + 20})`}
                className="cursor-pointer"
                onMouseEnter={() => setHovered(n.data)}
                onMouseLeave={() => setHovered(null)}
              >
                <circle
                  r={n.depth === 0 ? 7 : 5}
                  fill={fill}
                  stroke="#FFFFFF"
                  strokeWidth={1.5}
                />
                <text
                  dy={4}
                  x={n.children && n.children.length ? -10 : 10}
                  textAnchor={n.children && n.children.length ? "end" : "start"}
                  fill="currentColor"
                  className="text-ink text-[10px] font-mono select-none"
                >
                  {n.data.name}
                </text>
              </g>
            );
          })}
        </g>
      </svg>

      {hovered && (
        <div className="mt-2 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-surface px-3 py-2 text-xs shadow-sm">
          <div className="font-mono font-medium text-indigo">{hovered.fullPath}</div>
          {hovered.page ? (
            <div className="flex items-center gap-3 text-muted">
              <span>HTTP {hovered.page.status_code}</span>
              <span>Score: {hovered.page.page_score ?? "N/A"}</span>
              <span>{hovered.page.word_count} words</span>
            </div>
          ) : (
            <span className="text-muted">Directory / Segment Group</span>
          )}
        </div>
      )}
    </div>
  );
}
