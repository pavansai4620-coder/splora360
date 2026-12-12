import { useEffect, useRef } from "react";
import * as d3 from "d3";

export interface LinkNode {
  id: string;
  path: string;
  title: string;
  status_code: number;
  inbound_count: number;
  internal_equity: number;
}

export interface LinkEdge {
  source: string;
  target: string;
}

export function LinkGraphChart({
  nodes,
  edges,
}: {
  nodes: LinkNode[];
  edges: LinkEdge[];
}) {
  const svgRef = useRef<SVGSVGElement | null>(null);

  useEffect(() => {
    const svg = d3.select(svgRef.current);
    svg.selectAll("*").remove();
    if (!nodes.length) return;

    const width = 640;
    const height = 340;
    svg.attr("viewBox", `0 0 ${width} ${height}`);

    const simNodes = nodes.slice(0, 35).map((n) => ({ ...n })) as (LinkNode & d3.SimulationNodeDatum)[];
    const nodeSet = new Set(simNodes.map((n) => n.id));
    const simEdges = edges
      .filter((e) => nodeSet.has(e.source) && nodeSet.has(e.target))
      .map((e) => ({ ...e })) as d3.SimulationLinkDatum<LinkNode & d3.SimulationNodeDatum>[];

    const sim = d3
      .forceSimulation(simNodes)
      .force(
        "link",
        d3
          .forceLink<LinkNode & d3.SimulationNodeDatum, d3.SimulationLinkDatum<LinkNode & d3.SimulationNodeDatum>>(simEdges)
          .id((d) => d.id)
          .distance(68)
      )
      .force("charge", d3.forceManyBody().strength(-160))
      .force("center", d3.forceCenter(width / 2, height / 2))
      .force("collide", d3.forceCollide().radius(22));

    const link = svg
      .append("g")
      .attr("stroke", "#8367EE")
      .attr("stroke-opacity", 0.25)
      .selectAll("line")
      .data(simEdges)
      .join("line")
      .attr("stroke-width", 1.2);

    const node = svg
      .append("g")
      .selectAll("g")
      .data(simNodes)
      .join("g");

    node
      .append("circle")
      .attr("r", (d) => 6 + (d.internal_equity / 100) * 11)
      .attr("fill", (d) => (d.path === "/" ? "#5146D8" : "#8367EE"))
      .attr("stroke", "#FFFFFF")
      .attr("stroke-width", 2);

    node
      .append("title")
      .text((d) => `${d.path}\nEquity: ${d.internal_equity} | Inbound: ${d.inbound_count}`);

    node
      .append("text")
      .text((d) => (d.path.length > 18 ? `${d.path.slice(0, 16)}…` : d.path))
      .attr("x", 12)
      .attr("y", 4)
      .attr("font-size", "10px")
      .attr("font-family", "JetBrains Mono, monospace")
      .attr("fill", "currentColor")
      .attr("class", "text-muted");

    sim.on("tick", () => {
      link
        .attr("x1", (d: any) => d.source.x)
        .attr("y1", (d: any) => d.source.y)
        .attr("x2", (d: any) => d.target.x)
        .attr("y2", (d: any) => d.target.y);

      node.attr(
        "transform",
        (d) =>
          `translate(${Math.max(20, Math.min(width - 60, d.x || 0))},${Math.max(
            20,
            Math.min(height - 20, d.y || 0)
          )})`
      );
    });

    return () => {
      sim.stop();
    };
  }, [nodes, edges]);

  return <svg ref={svgRef} className="w-full h-[340px]" />;
}
