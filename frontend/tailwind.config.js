/** @type {import('tailwindcss').Config} */
export default {
  darkMode: ["class"],
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        display: ['"Plus Jakarta Sans"', "Inter", "sans-serif"],
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono"', "monospace"],
      },
      colors: {
        bg: "var(--bg-app)",
        surface: "var(--bg-surface)",
        "surface-muted": "var(--bg-surface-muted)",
        lavender: "var(--bg-lavender)",
        ink: "var(--text-primary)",
        muted: "var(--text-secondary)",
        border: "var(--border-subtle)",
        indigo: {
          DEFAULT: "#5146D8",
          hover: "#4338CA",
          soft: "var(--bg-lavender)",
        },
        violet: {
          DEFAULT: "#8367EE",
        },
        success: "#10B981",
        warning: "#F59E0B",
        error: "#EF4444",
        info: "#0EA5E9",
      },
      boxShadow: {
        card: "0 1px 2px rgba(23, 27, 53, 0.04), 0 8px 24px -12px rgba(81, 70, 216, 0.08)",
        elevated: "0 12px 32px -12px rgba(23, 27, 53, 0.14)",
      },
    },
  },
  plugins: [],
};
