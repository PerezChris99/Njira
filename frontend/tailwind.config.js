/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#1F2937",
        muted: "#6B7280",
        line: "#E5E7EB",
        paper: "#F5F5F5",
        sun: "#FFD54F",
        sky: "#4FC3F7",
      },
      boxShadow: { soft: "0 8px 30px rgba(31, 41, 55, .06)" },
      fontFamily: { sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"] },
    },
  },
  plugins: [],
};
