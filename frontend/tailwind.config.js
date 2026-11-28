/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#17243b",
        muted: "#77839a",
        canvas: "#f5f7fb",
        accent: "#326bff",
      },
      boxShadow: {
        card: "0 12px 35px rgba(27, 45, 80, 0.06)",
      },
    },
  },
  plugins: [],
};
