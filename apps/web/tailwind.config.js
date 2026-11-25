/** OpenConvert design tokens. Colours resolve to CSS variables (see src/styles.css) so light/dark share one system. */
/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: "#101827",
        teal: { DEFAULT: "#39D6C5", 600: "#22B8A8", 900: "#0E3B38" },
        electric: { DEFAULT: "#60A5FA", 600: "#3B82F6" },
        bg: "rgb(var(--bg) / <alpha-value>)",
        surface: "rgb(var(--surface) / <alpha-value>)",
        raised: "rgb(var(--raised) / <alpha-value>)",
        line: "rgb(var(--line) / <alpha-value>)",
        ink: "rgb(var(--ink) / <alpha-value>)",
        muted: "rgb(var(--muted) / <alpha-value>)",
        accent: "rgb(var(--accent) / <alpha-value>)",
        danger: "rgb(var(--danger) / <alpha-value>)",
        ok: "rgb(var(--ok) / <alpha-value>)",
      },
      fontFamily: { sans: ['"Inter Variable"', "Inter", "system-ui", "sans-serif"] },
      borderRadius: { xl: "14px", "2xl": "20px" },
    },
  },
  plugins: [],
};
