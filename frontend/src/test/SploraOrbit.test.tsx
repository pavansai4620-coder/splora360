import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { SploraOrbit } from "@/components/charts/SploraOrbit";
import { ProvenanceBadge } from "@/components/ui/primitives";
import { formatMs, formatNumber, scoreColor } from "@/lib/utils";

describe("SploraOrbit", () => {
  it("renders overall score and triggers pillar selection", () => {
    const onSelect = vi.fn();
    render(
      <SploraOrbit
        overallScore={89.6}
        pillars={{
          technical: 91.6,
          content: 92.3,
          performance: 80.8,
          links: 82.1,
          indexability: 99.6,
        }}
        onSelectPillar={onSelect}
      />
    );

    expect(screen.getByText("89.6")).toBeInTheDocument();
    expect(screen.getByText("Content")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Performance/i }));
    expect(onSelect).toHaveBeenCalledWith("performance");
  });
});

describe("ProvenanceBadge", () => {
  it("labels measured, estimated, partial, and unavailable metrics honestly", () => {
    const { rerender } = render(<ProvenanceBadge provenance="measured" />);
    expect(screen.getByText("Measured")).toBeInTheDocument();

    rerender(<ProvenanceBadge provenance="estimated" />);
    expect(screen.getByText("Estimated")).toBeInTheDocument();

    rerender(<ProvenanceBadge provenance="partial_import" />);
    expect(screen.getByText("Partial")).toBeInTheDocument();

    rerender(<ProvenanceBadge provenance="unavailable" />);
    expect(screen.getByText("N/A")).toBeInTheDocument();
  });
});

describe("Formatting utilities", () => {
  it("formats numbers, latencies, and N/A values consistently", () => {
    expect(formatNumber(null)).toBe("N/A");
    expect(formatNumber(1234)).toBe("1,234");
    expect(formatMs(undefined)).toBe("N/A");
    expect(formatMs(412.6)).toBe("413 ms");
    expect(scoreColor(85)).toBe("text-success");
    expect(scoreColor(60)).toBe("text-warning");
    expect(scoreColor(40)).toBe("text-error");
  });
});
